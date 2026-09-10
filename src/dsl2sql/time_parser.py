"""TimeParser — 动态获取业务年份，支持口语化时间解析"""

import re
from datetime import date, datetime
from typing import Optional

from dateutil.relativedelta import relativedelta


class TimeParser:
    """时间解析引擎：支持口语化表达 → 标准日期区间"""

    def __init__(
        self,
        business_year: Optional[int] = None,
        data_range: Optional[tuple[str, str]] = None,
    ):
        self.business_year = business_year or self._resolve_business_year(data_range)

    @staticmethod
    def _resolve_business_year(data_range: Optional[tuple[str, str]]) -> int:
        """优先级：数据最大年份 > 系统当前年"""
        if data_range:
            max_date = datetime.strptime(data_range[1], "%Y-%m-%d")
            return max_date.year
        return datetime.now().year

    def parse(self, text: str) -> tuple[Optional[tuple[str, str]], bool]:
        """
        返回: (time_range, needs_clarification)
        """
        text = text.strip()

        if m := re.match(r"(\d{4})年(\d{1,2})月", text):
            year, month = int(m.group(1)), int(m.group(2))
            return self._month_range(year, month), False

        if m := re.match(r"^(\d{1,2})月$", text):
            month = int(m.group(1))
            return self._month_range(self.business_year, month), False

        if text in ("上个月", "上月"):
            today = date.today()
            last_month = today - relativedelta(months=1)
            return self._month_range(last_month.year, last_month.month), False

        if m := re.match(r"(\d{4})年Q(\d)", text):
            year, quarter = int(m.group(1)), int(m.group(2))
            start_month = (quarter - 1) * 3 + 1
            end_month = start_month + 2
            start = date(year, start_month, 1)
            end = date(year, end_month, 1) + relativedelta(months=1, days=-1)
            return (start.isoformat(), end.isoformat()), False

        if text in ("双十一", "双11", "1111"):
            return None, True

        return None, False

    @staticmethod
    def _month_range(year: int, month: int) -> tuple[str, str]:
        start = date(year, month, 1)
        end = start + relativedelta(months=1, days=-1)
        return start.isoformat(), end.isoformat()
