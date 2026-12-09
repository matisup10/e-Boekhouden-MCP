"""Tests for filter-operator inputs on list tools and the bulk balances tool."""

from __future__ import annotations

import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from eboekhouden.filters import Filter
from eboekhouden.models.ledger import LedgerBalance
from eboekhouden_mcp.tools.filters import to_filter
from eboekhouden_mcp.tools.ledgers import (
    GetLedgerBalancesInput,
    GetLedgerBalancesTool,
    ListLedgersTool,
)
from eboekhouden_mcp.tools.mutations import ListMutationsInput, ListMutationsTool
from eboekhouden_mcp.tools.units import ListUnitsTool


class _RecordingService:
    def __init__(self, items=()):
        self._items = list(items)
        self.calls: list[dict] = []

    def _record(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(items=self._items, count=len(self._items))

    list = _record
    get_balances = _record


def _validated(tool, arguments: dict) -> dict:
    """Mirror the server: validate, then dump without None values."""
    return tool.input_schema.model_validate(arguments).model_dump(exclude_none=True)


async def test_plain_value_stays_an_exact_match():
    ledgers = _RecordingService()
    tool = ListLedgersTool()

    await tool.execute(
        SimpleNamespace(ledgers=ledgers), _validated(tool, {"code": "1020"})
    )

    assert ledgers.calls[0]["code"] == "1020"


async def test_operator_object_becomes_sdk_filter():
    ledgers = _RecordingService()
    tool = ListLedgersTool()
    args = _validated(
        tool,
        {
            "code": {"op": "like", "value": "10%"},
            "category": {"op": "not_eq", "value": "BAL"},
        },
    )

    await tool.execute(SimpleNamespace(ledgers=ledgers), args)

    code, category = ledgers.calls[0]["code"], ledgers.calls[0]["category"]
    assert isinstance(code, Filter) and code.to_param("code") == ("code[like]", "10%")
    assert category.to_param("category") == ("category[not_eq]", "BAL")


async def test_mutations_support_id_and_date_operators():
    mutations = _RecordingService()
    tool = ListMutationsTool()
    args = _validated(
        tool,
        {
            "id": {"op": "gte", "value": 100},
            "date": {"op": "range", "value": "2025-01-01,2025-03-31"},
        },
    )

    await tool.execute(SimpleNamespace(mutations=mutations), args)

    call = mutations.calls[0]
    assert call["id_filter"].to_param("id") == ("id[gte]", "100")
    assert call["date_filter"].to_param("date") == (
        "date[range]",
        "2025-01-01,2025-03-31",
    )


def test_plain_date_is_validated():
    assert ListMutationsInput(date="2025-02-01").date == datetime.date(2025, 2, 1)
    with pytest.raises(ValidationError):
        ListMutationsInput(date="01-02-2025")


@pytest.mark.parametrize(
    "value",
    [
        {"op": "like", "value": "2025-01-01"},  # like is not a date operator
        {"op": "range", "value": "2025-01-01"},  # range needs two bounds
        {"op": "range", "value": "2025-03-31,2025-01-01"},  # inverted range
        {"op": "gt", "value": "not-a-date"},
    ],
)
def test_invalid_date_filters_are_rejected(value):
    with pytest.raises(ValidationError):
        ListMutationsInput(date=value)


def test_date_range_whitespace_is_normalized():
    validated = ListMutationsInput(
        date={"op": "range", "value": " 2025-01-01 , 2025-03-31 "}
    )
    assert validated.date.value == "2025-01-01,2025-03-31"


@pytest.mark.parametrize(
    "value",
    [
        {"op": "range", "value": "1,x"},
        {"op": "range", "value": "20,10"},
        {"op": "eq", "value": True},
    ],
)
def test_invalid_int_filters_are_rejected(value):
    with pytest.raises(ValidationError):
        ListMutationsInput(id=value)


def test_ledger_balances_rejects_inverted_or_invalid_dates():
    with pytest.raises(ValidationError):
        GetLedgerBalancesInput(from_date="not-a-date")
    with pytest.raises(ValidationError):
        GetLedgerBalancesInput(from_date="2025-12-31", to_date="2025-01-01")


def test_to_filter_passes_none_and_scalars_through():
    assert to_filter(None) is None
    assert to_filter("abc") == "abc"
    assert to_filter(5, "int") == 5


async def test_units_accept_filters():
    units = _RecordingService()
    tool = ListUnitsTool()
    args = _validated(
        tool, {"singular": {"op": "like", "value": "st%"}, "plural": "uren"}
    )

    await tool.execute(SimpleNamespace(units=units), args)

    assert units.calls[0]["singular"].to_param("singular") == ("singular[like]", "st%")
    assert units.calls[0]["plural"] == "uren"


async def test_get_ledger_balances_returns_all_ledgers():
    ledgers = _RecordingService(
        [LedgerBalance(code="1010", type="FIN", balance=Decimal("88414.78"))]
    )
    tool = GetLedgerBalancesTool()
    args = _validated(tool, {"to_date": "2025-12-31", "cost_center_id": 3})

    result = await tool.execute(SimpleNamespace(ledgers=ledgers), args)

    assert ledgers.calls[0] == {
        "cost_center_id": 3,
        "from_date": None,
        "to_date": datetime.date(2025, 12, 31),
    }
    assert result["count"] == 1
    assert result["items"][0]["code"] == "1010"
