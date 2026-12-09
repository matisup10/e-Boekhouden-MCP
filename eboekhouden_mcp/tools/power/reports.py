"""Report / aggregate tools built from client-side rollups.

Trial balance, P&L, balance sheet, VAT summary, AR/AP aging, and ledger
transactions collapse multi-call accounting rollups into single MCP tool calls.
"""

from __future__ import annotations

import asyncio
import datetime
from collections import defaultdict
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal

from pydantic import Field, model_validator
from typing_extensions import Self

from eboekhouden_mcp.tools.base import BaseTool, ToolSchema
from eboekhouden_mcp.tools.power._helpers import (
    compact,
    parse_date,
    range_date_filter,
    round2,
    to_markdown_table,
)

if TYPE_CHECKING:
    from eboekhouden import EBoekhoudenClient

_SCAN_LIMIT_DEFAULT = 500
_MAX_DETAILS_DEFAULT = 50
_MAX_FETCHES_DEFAULT = 200
_ZERO = Decimal(0)


def _pdate(value: Any) -> datetime.date | None:
    return parse_date(value)


def _iso_or_none(value: datetime.date | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime.date):
        return value.isoformat()
    return str(value)


# --------------------------------------------------------------------------- #
# ledger balance rollups: trial balance, P&L, balance sheet
# --------------------------------------------------------------------------- #


def _ledger_balances(
    client: EBoekhoudenClient,
    *,
    from_date: datetime.date | None,
    to_date: datetime.date | None,
    cost_center_id: int | None,
    categories: set[str] | None = None,
) -> list[dict[str, Any]]:
    ledgers = [
        ledger
        for ledger in client.ledgers.iter_all(limit=2000)
        if categories is None or ledger.category in categories
    ]
    if not ledgers:
        return []

    if hasattr(client.ledgers, "get_balances"):
        bulk = client.ledgers.get_balances(
            cost_center_id=cost_center_id,
            from_date=from_date,
            to_date=to_date,
        )
        balances_by_code = {
            item.code: Decimal(str(item.balance)) for item in bulk.items
        }
        return [
            {
                "ledger_id": ledger.id,
                "code": ledger.code,
                "description": ledger.description,
                "category": ledger.category,
                "balance": balances_by_code.get(ledger.code, _ZERO),
            }
            for ledger in ledgers
        ]

    rows: list[dict[str, Any]] = []
    for ledger in ledgers:
        balance = client.ledgers.get_balance(
            ledger.id,
            cost_center_id=cost_center_id,
            from_date=from_date,
            to_date=to_date,
        )
        rows.append(
            {
                "ledger_id": ledger.id,
                "code": ledger.code,
                "description": ledger.description,
                "category": ledger.category,
                "balance": Decimal(str(balance.balance)),
            }
        )
    return rows


def _serialize_balance_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**row, "balance": round2(row["balance"])} for row in rows]


class _PeriodInput(ToolSchema):
    from_date: datetime.date | None = Field(
        default=None, description="Period start (YYYY-MM-DD)"
    )
    to_date: datetime.date | None = Field(
        default=None, description="Period end (YYYY-MM-DD)"
    )
    cost_center_id: int | None = Field(
        default=None, ge=1, description="Restrict to a single cost center"
    )
    format: Literal["json", "markdown"] | None = Field(
        default="json", description="'json' (default) or 'markdown'"
    )

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("from_date must be on or before to_date")
        return self


class TrialBalanceInput(_PeriodInput):
    category: str | None = Field(
        default=None,
        description="Restrict to one ledger category (e.g. BAL, VW, FIN, DEB, CRED)",
    )


def _run_trial_balance(
    client: EBoekhoudenClient, arguments: dict[str, Any]
) -> dict[str, Any]:
    category = arguments.get("category")
    categories = {category} if category else None
    raw_rows = _ledger_balances(
        client,
        from_date=_pdate(arguments.get("from_date")),
        to_date=_pdate(arguments.get("to_date")),
        cost_center_id=arguments.get("cost_center_id"),
        categories=categories,
    )

    bucket_totals: dict[str, Decimal] = defaultdict(lambda: _ZERO)
    bucket_accounts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    grand_total = _ZERO
    serialized_rows = _serialize_balance_rows(raw_rows)
    for raw_row, serialized in zip(raw_rows, serialized_rows):
        cat = raw_row["category"]
        bucket_totals[cat] += raw_row["balance"]
        bucket_accounts[cat].append(serialized)
        grand_total += raw_row["balance"]

    by_category = {
        cat: {
            "total": round2(bucket_totals[cat]),
            "accounts": bucket_accounts[cat],
        }
        for cat in bucket_accounts
    }

    result: dict[str, Any] = {
        "from_date": _iso_or_none(arguments.get("from_date")),
        "to_date": _iso_or_none(arguments.get("to_date")),
        "account_count": len(serialized_rows),
        "by_category": by_category,
        "grand_total": round2(grand_total),
    }
    if arguments.get("format") == "markdown":
        result["markdown"] = to_markdown_table(
            serialized_rows, ["code", "description", "category", "balance"]
        )
    return result


class TrialBalanceTool(BaseTool):
    """Trial balance across all ledgers, grouped by category."""

    name = "get_trial_balance"
    description = (
        "Trial balance: the balance of every ledger over an optional period, grouped by category "
        "(BAL/VW/etc.) with subtotals and a grand total. One call instead of get_ledger_balance per account."
    )
    input_schema = TrialBalanceInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        return await asyncio.to_thread(_run_trial_balance, client, arguments)


def _run_profit_loss(
    client: EBoekhoudenClient, arguments: dict[str, Any]
) -> dict[str, Any]:
    raw_rows = _ledger_balances(
        client,
        from_date=_pdate(arguments.get("from_date")),
        to_date=_pdate(arguments.get("to_date")),
        cost_center_id=arguments.get("cost_center_id"),
        categories={"VW"},
    )
    expense_total = sum((r["balance"] for r in raw_rows if r["balance"] > 0), _ZERO)
    revenue_total = -sum((r["balance"] for r in raw_rows if r["balance"] < 0), _ZERO)
    serialized = _serialize_balance_rows(raw_rows)
    expenses = [r for r in serialized if r["balance"] > 0]
    revenue = [r for r in serialized if r["balance"] < 0]

    result: dict[str, Any] = {
        "from_date": _iso_or_none(arguments.get("from_date")),
        "to_date": _iso_or_none(arguments.get("to_date")),
        "revenue_total": round2(revenue_total),
        "expense_total": round2(expense_total),
        "net_result": round2(revenue_total - expense_total),
        "revenue": revenue,
        "expenses": expenses,
    }
    if arguments.get("format") == "markdown":
        result["markdown"] = to_markdown_table(
            serialized, ["code", "description", "balance"]
        )
    return result


class ProfitLossTool(BaseTool):
    """Profit & loss over the VW (result) ledgers."""

    name = "get_profit_loss"
    description = (
        "Profit & loss over the period: revenue vs expense across VW ledgers and the net result. "
        "Convention: positive balance = debit (expense), negative = credit (revenue)."
    )
    input_schema = _PeriodInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        return await asyncio.to_thread(_run_profit_loss, client, arguments)


def _run_balance_sheet(
    client: EBoekhoudenClient, arguments: dict[str, Any]
) -> dict[str, Any]:
    raw_rows = _ledger_balances(
        client,
        from_date=_pdate(arguments.get("from_date")),
        to_date=_pdate(arguments.get("to_date")),
        cost_center_id=arguments.get("cost_center_id"),
        categories={"BAL"},
    )
    assets_total = sum((r["balance"] for r in raw_rows if r["balance"] > 0), _ZERO)
    liabilities_total = -sum(
        (r["balance"] for r in raw_rows if r["balance"] < 0), _ZERO
    )
    serialized = _serialize_balance_rows(raw_rows)

    result: dict[str, Any] = {
        "as_of": _iso_or_none(arguments.get("to_date")),
        "assets_total": round2(assets_total),
        "liabilities_total": round2(liabilities_total),
        "difference": round2(assets_total - liabilities_total),
        "rows": serialized,
    }
    if arguments.get("format") == "markdown":
        result["markdown"] = to_markdown_table(
            serialized, ["code", "description", "balance"]
        )
    return result


class BalanceSheetTool(BaseTool):
    """Balance sheet over the BAL ledgers."""

    name = "get_balance_sheet"
    description = (
        "Balance sheet: assets vs liabilities across BAL ledgers with totals. "
        "Convention: positive balance = debit (asset), negative = credit (liability/equity)."
    )
    input_schema = _PeriodInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        return await asyncio.to_thread(_run_balance_sheet, client, arguments)


# --------------------------------------------------------------------------- #
# VAT summary
# --------------------------------------------------------------------------- #


class VatSummaryInput(ToolSchema):
    date_from: datetime.date | None = Field(
        default=None, description="Period start (YYYY-MM-DD)"
    )
    date_to: datetime.date | None = Field(
        default=None, description="Period end (YYYY-MM-DD)"
    )
    max_details: int = Field(
        default=_MAX_DETAILS_DEFAULT,
        ge=1,
        le=2000,
        description="Max mutations to hydrate (accuracy is bounded by this; raise for full periods)",
    )
    scan_limit: int = Field(
        default=_SCAN_LIMIT_DEFAULT,
        ge=1,
        le=2000,
        description="Max candidate mutations pulled before hydration (1-2000)",
    )
    format: Literal["json", "markdown"] | None = Field(
        default="json", description="'json' (default) or 'markdown'"
    )

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be on or before date_to")
        return self


def _run_vat_summary(
    client: EBoekhoudenClient, arguments: dict[str, Any]
) -> dict[str, Any]:
    scan_limit = min(int(arguments.get("scan_limit", _SCAN_LIMIT_DEFAULT)), 2000)
    max_details = int(arguments.get("max_details", _MAX_DETAILS_DEFAULT))

    candidates = client.mutations.list(
        limit=scan_limit,
        date_filter=range_date_filter(
            arguments.get("date_from"), arguments.get("date_to")
        ),
    ).items
    truncated = len(candidates) > max_details or len(candidates) >= scan_limit
    selected = candidates[:max_details]

    totals: dict[str, Decimal] = defaultdict(lambda: _ZERO)
    for item in selected:
        detail = client.mutations.get(item.id)
        vat_entries = detail.vat or []
        if vat_entries:
            for entry in vat_entries:
                code = str(entry.vat_code)
                totals[code] += Decimal(str(entry.amount))
        else:
            for row in detail.rows:
                if row.vat_amount is not None and row.vat_code:
                    totals[str(row.vat_code)] += Decimal(str(row.vat_amount))

    by_code = [
        {"vat_code": code, "amount": round2(amount)}
        for code, amount in sorted(totals.items())
    ]
    result: dict[str, Any] = {
        "date_from": _iso_or_none(arguments.get("date_from")),
        "date_to": _iso_or_none(arguments.get("date_to")),
        "mutations_scanned": len(selected),
        "truncated": truncated,
        "by_code": by_code,
        "total_vat": round2(sum(totals.values(), _ZERO)),
    }
    if truncated:
        result["hint"] = (
            "Not all mutations in range were hydrated; raise max_details/scan_limit or narrow the period for exact figures."
        )
    if arguments.get("format") == "markdown":
        result["markdown"] = to_markdown_table(by_code, ["vat_code", "amount"])
    return result


class VatSummaryTool(BaseTool):
    """VAT totals per code over a period."""

    name = "get_vat_summary"
    description = (
        "VAT summary over a period: total VAT per VAT code across mutations, with an overall total. "
        "Hydrates mutation detail (bounded by max_details) since the VAT breakdown is detail-only."
    )
    input_schema = VatSummaryInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        return await asyncio.to_thread(_run_vat_summary, client, arguments)


# --------------------------------------------------------------------------- #
# AR/AP aging
# --------------------------------------------------------------------------- #

_BUCKETS = ("0-30", "31-60", "61-90", "90+")


def _bucket_for(age_days: int) -> str:
    if age_days <= 30:
        return "0-30"
    if age_days <= 60:
        return "31-60"
    if age_days <= 90:
        return "61-90"
    return "90+"


def _age_side(
    client: EBoekhoudenClient, cred_deb: str, reference: datetime.date
) -> dict[str, Any]:
    per_relation: dict[int, dict[str, Any]] = {}
    bucket_totals: dict[str, Decimal] = {bucket: _ZERO for bucket in _BUCKETS}
    grand_total = _ZERO

    for invoice in client.mutations.iter_outstanding(cred_deb):
        amount = Decimal(str(invoice.outstanding_amount))
        age = (reference - invoice.date).days
        bucket = _bucket_for(age)
        bucket_totals[bucket] += amount
        grand_total += amount

        relation = per_relation.setdefault(
            invoice.relation_id,
            {
                "relation_id": invoice.relation_id,
                "company": invoice.company,
                "total": _ZERO,
                "buckets": {b: _ZERO for b in _BUCKETS},
            },
        )
        relation["total"] += amount
        relation["buckets"][bucket] += amount

    serialized_relations = [
        {
            "relation_id": rel["relation_id"],
            "company": rel["company"],
            "total": round2(rel["total"]),
            "buckets": {b: round2(rel["buckets"][b]) for b in _BUCKETS},
        }
        for rel in per_relation.values()
    ]

    return {
        "total": round2(grand_total),
        "bucket_totals": {b: round2(bucket_totals[b]) for b in _BUCKETS},
        "relations": serialized_relations,
    }


class ArApAgingInput(ToolSchema):
    cred_deb: Literal["D", "C"] | None = Field(
        default=None,
        description="'D' debtors (AR) or 'C' creditors (AP). Omit for both.",
    )
    reference_date: datetime.date | None = Field(
        default=None,
        description="Age invoices relative to this date (YYYY-MM-DD). Defaults to today.",
    )
    format: Literal["json", "markdown"] | None = Field(
        default="json", description="'json' (default) or 'markdown'"
    )


def _run_ar_ap_aging(
    client: EBoekhoudenClient, arguments: dict[str, Any]
) -> dict[str, Any]:
    reference = _pdate(arguments.get("reference_date")) or datetime.date.today()
    requested = arguments.get("cred_deb")
    sides = [requested] if requested else ["D", "C"]

    result: dict[str, Any] = {"reference_date": reference.isoformat()}
    for side in sides:
        key = "debtors" if side == "D" else "creditors"
        result[key] = _age_side(client, side, reference)

    if arguments.get("format") == "markdown":
        markdowns = []
        for side in sides:
            key = "debtors" if side == "D" else "creditors"
            rows = [
                {
                    "relation_id": r["relation_id"],
                    "company": r["company"],
                    "total": r["total"],
                }
                for r in result[key]["relations"]
            ]
            markdowns.append(
                f"### {key}\n"
                + to_markdown_table(rows, ["relation_id", "company", "total"])
            )
        result["markdown"] = "\n\n".join(markdowns)
    return result


class ArApAgingTool(BaseTool):
    """Outstanding AR/AP aged into buckets, per relation."""

    name = "get_ar_ap_aging"
    description = (
        "Accounts receivable / payable aging: outstanding invoices bucketed by age "
        "(0-30/31-60/61-90/90+) per relation, with bucket and grand totals. 'D'=debtors, 'C'=creditors."
    )
    input_schema = ArApAgingInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        return await asyncio.to_thread(_run_ar_ap_aging, client, arguments)


# --------------------------------------------------------------------------- #
# ledger transactions
# --------------------------------------------------------------------------- #


class LedgerTransactionsInput(ToolSchema):
    ledger_id: int = Field(
        ge=1, description="Ledger account id to report transactions for"
    )
    date_from: datetime.date | None = Field(
        default=None, description="On/after date (YYYY-MM-DD)"
    )
    date_to: datetime.date | None = Field(
        default=None, description="On/before date (YYYY-MM-DD)"
    )
    max_details: int = Field(
        default=_MAX_DETAILS_DEFAULT,
        ge=1,
        le=2000,
        description="Max matching mutations to return (1-2000)",
    )
    scan_limit: int = Field(
        default=_SCAN_LIMIT_DEFAULT,
        ge=1,
        le=2000,
        description="Max candidate mutations pulled before filtering (1-2000)",
    )
    max_fetches: int = Field(
        default=_MAX_FETCHES_DEFAULT,
        ge=1,
        le=2000,
        description="Max detail API fetches during scanning (1-2000)",
    )
    verbose: bool = Field(
        default=False, description="Return raw JSON instead of compact output"
    )

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be on or before date_to")
        return self


def _run_ledger_transactions(
    client: EBoekhoudenClient, arguments: dict[str, Any]
) -> dict[str, Any]:
    ledger_id = arguments["ledger_id"]
    verbose = bool(arguments.get("verbose", False))
    scan_limit = min(int(arguments.get("scan_limit", _SCAN_LIMIT_DEFAULT)), 2000)
    max_details = int(arguments.get("max_details", _MAX_DETAILS_DEFAULT))
    max_fetches = int(arguments.get("max_fetches", _MAX_FETCHES_DEFAULT))

    candidates = client.mutations.list(
        limit=scan_limit,
        date_filter=range_date_filter(
            arguments.get("date_from"), arguments.get("date_to")
        ),
    ).items
    scan_truncated = len(candidates) >= scan_limit

    rows: list[dict[str, Any]] = []
    total = _ZERO
    scanned = 0
    output_truncated = False
    for item in candidates:
        if scanned >= max_fetches:
            output_truncated = True
            break
        detail = client.mutations.get(item.id)
        scanned += 1
        row_amount = sum(
            (
                Decimal(str(row.amount))
                for row in detail.rows
                if row.ledger_id == ledger_id
            ),
            _ZERO,
        )
        header_match = detail.ledger_id == ledger_id
        if row_amount == _ZERO and not header_match:
            continue
        ledger_amount = row_amount if row_amount != _ZERO else Decimal(str(item.amount))
        total += ledger_amount
        entry = {
            "mutation_id": detail.id,
            "date": item.date,
            "type": detail.type,
            "invoice_number": detail.invoice_number,
            "relation_id": detail.relation_id,
            "ledger_amount": round2(ledger_amount),
        }
        rows.append(entry if verbose else compact(entry))
        if len(rows) >= max_details:
            output_truncated = scanned < len(candidates)
            break

    truncated = scan_truncated or output_truncated
    result: dict[str, Any] = {
        "ledger_id": ledger_id,
        "date_from": _iso_or_none(arguments.get("date_from")),
        "date_to": _iso_or_none(arguments.get("date_to")),
        "count": len(rows),
        "scanned": scanned,
        "total": round2(total),
        "truncated": truncated,
        "items": rows,
    }
    if truncated:
        result["hint"] = (
            "Narrow the date range or raise max_fetches/max_details/scan_limit to inspect more mutations."
        )
    return result


class LedgerTransactionsTool(BaseTool):
    """All mutations touching a ledger over a period, with a running total."""

    name = "get_ledger_transactions"
    description = (
        "Every mutation that touches a given ledger (on the header or any line) over a period, "
        "with the per-mutation amount attributable to that ledger and a running total."
    )
    input_schema = LedgerTransactionsInput

    async def execute(
        self, client: EBoekhoudenClient, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        return await asyncio.to_thread(_run_ledger_transactions, client, arguments)
