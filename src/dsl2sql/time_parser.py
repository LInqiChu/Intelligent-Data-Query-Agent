"""TimeParser — infer the business year and parse everyday time phrases."""

import re
from datetime import date, datetime
from typing import Optional

from dateutil.relativedelta import relativedelta

_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_PATTERN = "|".join(sorted(_MONTHS, key=len, reverse=True))
# "may" is also an English verb, so a bare month search skips it unless the whole phrase is "may".
_BARE_MONTH_PATTERN = "|".join(
    name for name in sorted(_MONTHS, key=len, reverse=True) if name != "may"
)
_SINGLES_DAY = re.compile(
    r"\b(singles'? day|double eleven|double 11|11\.11)\b",
    re.IGNORECASE,
)


class TimeParser:
    """Parse everyday time phrases into a standard date range."""

    def __init__(
        self,
        business_year: Optional[int] = None,
        data_range: Optional[tuple[str, str]] = None,
    ):
        self.business_year = business_year or self._resolve_business_year(data_range)

    @staticmethod
    def _resolve_business_year(data_range: Optional[tuple[str, str]]) -> int:
        """Prefer the latest year in the data, then the current calendar year."""
        if data_range:
            max_date = datetime.strptime(data_range[1], "%Y-%m-%d")
            return max_date.year
        return datetime.now().year

    def parse(self, text: str) -> tuple[Optional[tuple[str, str]], bool]:
        """
        Returns (time_range, needs_clarification).
        """
        text = text.strip()
        lower = text.lower()

        if _SINGLES_DAY.search(lower):
            return None, True

        if m := re.search(r"\b(\d{4})\s*q([1-4])\b", lower):
            return self._quarter_range(int(m.group(1)), int(m.group(2))), False

        if m := re.search(r"\bq([1-4])\s*(\d{4})\b", lower):
            return self._quarter_range(int(m.group(2)), int(m.group(1))), False

        if m := re.search(rf"\b({_MONTH_PATTERN})\s+(\d{{4}})\b", lower):
            return self._month_range(int(m.group(2)), _MONTHS[m.group(1)]), False

        if m := re.search(rf"\b(\d{{4}})\s+({_MONTH_PATTERN})\b", lower):
            return self._month_range(int(m.group(1)), _MONTHS[m.group(2)]), False

        if m := re.search(r"\b(\d{4})[-/](\d{1,2})\b", text):
            month = int(m.group(2))
            if 1 <= month <= 12:
                return self._month_range(int(m.group(1)), month), False

        if re.search(r"\blast month\b|\bprevious month\b", lower):
            today = date.today()
            last_month = today - relativedelta(months=1)
            return self._month_range(last_month.year, last_month.month), False

        if lower == "may":
            return self._month_range(self.business_year, 5), False

        if m := re.search(rf"\b({_BARE_MONTH_PATTERN})\b", lower):
            return self._month_range(self.business_year, _MONTHS[m.group(1)]), False

        return None, False

    @staticmethod
    def _quarter_range(year: int, quarter: int) -> tuple[str, str]:
        start_month = (quarter - 1) * 3 + 1
        end_month = start_month + 2
        start = date(year, start_month, 1)
        end = date(year, end_month, 1) + relativedelta(months=1, days=-1)
        return start.isoformat(), end.isoformat()

    @staticmethod
    def _month_range(year: int, month: int) -> tuple[str, str]:
        start = date(year, month, 1)
        end = start + relativedelta(months=1, days=-1)
        return start.isoformat(), end.isoformat()
