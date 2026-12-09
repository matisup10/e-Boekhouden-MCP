"""Filter operator inputs for list tools.

Every e-Boekhouden list filter accepts one operator per parameter (see the
"Filters" section of https://api.e-boekhouden.nl/scalar/). Tool fields accept
either a plain value (exact match) or ``{"op": ..., "value": ...}``.
"""

from __future__ import annotations

import datetime
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from typing_extensions import Self

from eboekhouden.filters import DateFilter, Filter, IntFilter, StringFilter
from eboekhouden_mcp.tools.base import ToolSchema

STRING_FILTER_HELP = (
    "Exact value, or {op, value} with op eq/not_eq/like/not_like "
    "(like uses % for any characters and ? for one, e.g. '%BV%')"
)
DATE_FILTER_HELP = (
    "Exact date (YYYY-MM-DD), or {op, value} with op eq/not_eq/gt/gte/lt/lte/range "
    "(range value is 'start,end', inclusive)"
)
INT_FILTER_HELP = (
    "Exact number, or {op, value} with op eq/not_eq/gt/gte/lt/lte/range "
    "(range value is 'low,high', inclusive)"
)

RangeOp = Literal["eq", "not_eq", "gt", "gte", "lt", "lte", "range"]


def _split_range(value: str) -> list[str]:
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 2 or not all(parts):
        raise ValueError("range value must be 'start,end'")
    return parts


class StringFilterInput(ToolSchema):
    """String filter with an explicit operator."""

    op: Literal["eq", "not_eq", "like", "not_like"]
    value: str


class DateFilterInput(ToolSchema):
    """Date filter with an explicit operator."""

    op: RangeOp
    value: str = Field(description="YYYY-MM-DD, or 'start,end' for range")

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.op == "range":
            parts = _split_range(self.value)
            start = datetime.date.fromisoformat(parts[0])
            end = datetime.date.fromisoformat(parts[1])
            if start > end:
                raise ValueError("range start date must be on or before end date")
            self.value = f"{start.isoformat()},{end.isoformat()}"
        else:
            parsed = datetime.date.fromisoformat(self.value.strip())
            self.value = parsed.isoformat()
        return self


class IntFilterInput(ToolSchema):
    """Integer filter with an explicit operator."""

    op: RangeOp
    value: int | str = Field(description="Number, or 'low,high' for range")

    @field_validator("value", mode="before")
    @classmethod
    def reject_bool(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("boolean value is not a valid integer filter")
        return value

    @model_validator(mode="after")
    def validate_numbers(self) -> Self:
        if self.op == "range":
            parts = _split_range(str(self.value))
            low = int(parts[0])
            high = int(parts[1])
            if low > high:
                raise ValueError("range lower bound must be <= upper bound")
            self.value = f"{low},{high}"
        else:
            self.value = int(str(self.value).strip())
        return self


StringFilterArg = str | StringFilterInput
DateFilterArg = datetime.date | DateFilterInput
IntFilterArg = int | IntFilterInput

_FILTER_CLASSES: dict[str, type[Filter]] = {
    "string": StringFilter,
    "date": DateFilter,
    "int": IntFilter,
}


def to_filter(value: Any, kind: Literal["string", "date", "int"] = "string") -> Any:
    """Convert a validated tool argument into an SDK filter or plain value."""
    if isinstance(value, (StringFilterInput, DateFilterInput, IntFilterInput)):
        return _FILTER_CLASSES[kind](value.op, value.value)
    if isinstance(value, dict):
        return _FILTER_CLASSES[kind](value["op"], value["value"])
    return value
