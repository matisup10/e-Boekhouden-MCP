"""Ledger tools for the e-Boekhouden MCP server."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Any

from pydantic import Field, model_validator
from typing_extensions import Self

from eboekhouden.models.ledger import CreateLedger, PatchLedger
from eboekhouden_mcp.tools.base import BaseTool, PaginatedInput, ToolSchema
from eboekhouden_mcp.tools.filters import (
    STRING_FILTER_HELP,
    StringFilterArg,
    to_filter,
)

if TYPE_CHECKING:
    from eboekhouden import EBoekhoudenClient


class ListLedgersInput(PaginatedInput):
    """Input schema for list_ledgers tool."""

    code: StringFilterArg | None = Field(
        default=None, description=f"Filter by ledger code. {STRING_FILTER_HELP}"
    )
    category: StringFilterArg | None = Field(
        default=None,
        description=f"Filter by category (BAL, VW, etc.). {STRING_FILTER_HELP}",
    )


class ListLedgersTool(BaseTool):
    """List all ledger accounts."""

    name = "list_ledgers"
    description = "List all ledger accounts (chart of accounts) with optional filters for code and category"
    input_schema = ListLedgersInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        result = client.ledgers.list(
            limit=arguments.get("limit"),
            offset=arguments.get("offset"),
            code=to_filter(arguments.get("code")),
            category=to_filter(arguments.get("category")),
        )
        return {
            "count": result.count,
            "items": [item.model_dump() for item in result.items],
        }


class GetLedgerInput(ToolSchema):
    """Input schema for get_ledger tool."""

    id: int = Field(ge=1, description="Ledger ID")


class GetLedgerTool(BaseTool):
    """Get a ledger account by ID."""

    name = "get_ledger"
    description = "Get full details of a ledger account by ID"
    input_schema = GetLedgerInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        ledger = client.ledgers.get(arguments["id"])
        return ledger.model_dump()


class CreateLedgerInput(ToolSchema):
    """Input schema for create_ledger tool."""

    code: str = Field(description="Ledger code (max 10 chars)")
    description: str = Field(description="Ledger description (max 200 chars)")
    category: str = Field(description="Category: BAL (balance sheet), VW (P&L), etc.")


class CreateLedgerTool(BaseTool):
    """Create a new ledger account."""

    name = "create_ledger"
    description = "Create a new ledger account with code, description, and category"
    input_schema = CreateLedgerInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        ledger_data = CreateLedger(
            code=arguments["code"],
            description=arguments["description"],
            category=arguments["category"],
        )
        ledger_id = client.ledgers.create(ledger_data)
        return {"id": ledger_id}


class UpdateLedgerInput(ToolSchema):
    """Input schema for update_ledger tool."""

    id: int = Field(ge=1, description="Ledger ID to update")
    code: str | None = Field(default=None, description="Ledger code")
    description: str | None = Field(default=None, description="Ledger description")


class UpdateLedgerTool(BaseTool):
    """Update an existing ledger account."""

    name = "update_ledger"
    description = "Update an existing ledger account's code or description"
    input_schema = UpdateLedgerInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        ledger_id = arguments["id"]
        ledger_data = PatchLedger(
            code=arguments.get("code"),
            description=arguments.get("description"),
        )
        client.ledgers.update(ledger_id, ledger_data)
        return {"success": True, "id": ledger_id}


def _coerce_date(value: datetime.date | str | None) -> datetime.date | None:
    if value is None or isinstance(value, datetime.date):
        return value
    return datetime.date.fromisoformat(value)


class _LedgerDateRangeInput(ToolSchema):
    cost_center_id: int | None = Field(
        default=None, ge=1, description="Filter by cost center ID"
    )
    from_date: datetime.date | None = Field(
        default=None, description="Start date for period balance (YYYY-MM-DD)"
    )
    to_date: datetime.date | None = Field(
        default=None, description="End date for balance, inclusive (YYYY-MM-DD)"
    )

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("from_date must be on or before to_date")
        return self


class GetLedgerBalanceInput(_LedgerDateRangeInput):
    """Input schema for get_ledger_balance tool."""

    id: int = Field(ge=1, description="Ledger ID")


class GetLedgerBalanceTool(BaseTool):
    """Get the balance of a ledger account."""

    name = "get_ledger_balance"
    description = "Get the balance of a ledger account, optionally filtered by cost center and date range"
    input_schema = GetLedgerBalanceInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        balance = client.ledgers.get_balance(
            arguments["id"],
            cost_center_id=arguments.get("cost_center_id"),
            from_date=_coerce_date(arguments.get("from_date")),
            to_date=_coerce_date(arguments.get("to_date")),
        )
        return balance.model_dump()


class GetLedgerBalancesInput(_LedgerDateRangeInput):
    """Input schema for get_ledger_balances tool."""


class GetLedgerBalancesTool(BaseTool):
    """Get the balances of all ledger accounts in one call."""

    name = "get_ledger_balances"
    description = (
        "Get the balance of every ledger account in one call (code, type, balance), "
        "optionally filtered by cost center and date range. Prefer this over "
        "calling get_ledger_balance per ledger"
    )
    input_schema = GetLedgerBalancesInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        result = client.ledgers.get_balances(
            cost_center_id=arguments.get("cost_center_id"),
            from_date=_coerce_date(arguments.get("from_date")),
            to_date=_coerce_date(arguments.get("to_date")),
        )
        return {
            "count": result.count,
            "items": [item.model_dump() for item in result.items],
        }
