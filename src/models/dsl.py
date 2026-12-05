"""QueryDSL Pydantic schema — JSON structure only. Does not touch MetricStore."""

from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class TimeGrain(str, Enum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


class FilterOp(str, Enum):
    EQ = "="
    NE = "!="
    IN = "in"
    BETWEEN = "between"
    GT = ">"
    LT = "<"


class Filter(BaseModel):
    field: str
    op: FilterOp
    value: str | list[str]


class OrderBy(BaseModel):
    field: str
    direction: Literal["asc", "desc"] = "desc"


class QueryDSL(BaseModel):
    """Pydantic layer: validate JSON shape only. Does not access MetricStore."""

    metric_id: str
    dimensions: list[str] = []
    filters: list[Filter] = []
    time_range: Optional[tuple[str, str]] = None
    time_grain: Optional[TimeGrain] = None
    order_by: Optional[OrderBy] = None
    limit: int = Field(default=100, le=1000)

    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    ambiguous_metrics: list[str] = []

    @field_validator("limit")
    @classmethod
    def limit_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("limit must be positive")
        return v

    @field_validator("time_range", mode="before")
    @classmethod
    def coerce_time_range(cls, v: Any) -> Any:
        """Models often return [], null, or omit the field. An empty list means not provided."""
        if v is None or v == "" or v == []:
            return None
        return v

    @field_validator("order_by", mode="before")
    @classmethod
    def coerce_order_by(cls, v: Any) -> Any:
        if v is None or v == "" or v == {} or v == []:
            return None
        return v

    @field_validator("time_grain", mode="before")
    @classmethod
    def coerce_time_grain(cls, v: Any) -> Any:
        if v is None or v == "" or v == []:
            return None
        return v

    @field_validator("time_range")
    @classmethod
    def time_range_format(
        cls, v: Optional[tuple[str, str]]
    ) -> Optional[tuple[str, str]]:
        if v is None:
            return v
        if len(v) != 2:
            raise ValueError("time_range must contain exactly 2 dates")
        for date_str in v:
            if len(str(date_str)) != 10 or str(date_str)[4] != "-":
                raise ValueError(
                    f"Invalid date format: {date_str}, expected YYYY-MM-DD"
                )
        return (str(v[0]), str(v[1]))
