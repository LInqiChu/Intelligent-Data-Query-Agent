"""TimeParser 时间解析单测 — 动态业务年份"""

from src.dsl2sql.time_parser import TimeParser


class TestTimeParser:
    def test_month_without_year_uses_data_max_year(self):
        """BadCase1: '10月' 自动补全 business_year=2025 (数据最大年份)"""
        parser = TimeParser(data_range=("2024-01-01", "2025-06-30"))
        result, needs_clarify = parser.parse("10月")
        assert needs_clarify is False
        assert result == ("2025-10-01", "2025-10-31")

    def test_double_eleven_needs_clarify(self):
        parser = TimeParser(data_range=("2024-01-01", "2025-06-30"))
        result, needs_clarify = parser.parse("双十一")
        assert needs_clarify is True
        assert result is None

    def test_explicit_year_month(self):
        parser = TimeParser(data_range=("2024-01-01", "2025-06-30"))
        result, needs_clarify = parser.parse("2024年10月")
        assert needs_clarify is False
        assert result == ("2024-10-01", "2024-10-31")

    def test_last_month(self):
        parser = TimeParser(data_range=("2024-01-01", "2025-06-30"))
        result, needs_clarify = parser.parse("上个月")
        assert needs_clarify is False
        assert result is not None
        assert len(result[0]) == 10

    def test_explicit_business_year_override(self):
        parser = TimeParser(business_year=2024)
        result, needs_clarify = parser.parse("10月")
        assert result == ("2024-10-01", "2024-10-31")

    def test_quarter(self):
        parser = TimeParser(data_range=("2024-01-01", "2025-06-30"))
        result, needs_clarify = parser.parse("2024年Q3")
        assert needs_clarify is False
        assert result == ("2024-07-01", "2024-09-30")

    def test_fallback_to_system_year(self):
        parser = TimeParser()
        result, needs_clarify = parser.parse("2024年10月")
        assert result == ("2024-10-01", "2024-10-31")
