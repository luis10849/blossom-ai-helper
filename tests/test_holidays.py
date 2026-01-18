"""Tests for the holidays tool."""

import pytest
from datetime import date
from unittest.mock import AsyncMock, patch, MagicMock

from src.tools.holidays import (
    Holiday,
    HolidayCache,
    format_holidays_for_llm,
    get_us_holidays,
    get_next_business_day,
    is_federal_holiday,
)


class TestHolidayCache:
    """Tests for the holiday cache."""

    def test_cache_set_and_get(self):
        """Test setting and getting from cache."""
        cache = HolidayCache()
        holidays = [
            Holiday(
                date="2024-01-01",
                name="New Year's Day",
                local_name="New Year's Day",
            )
        ]

        cache.set(2024, holidays)
        result = cache.get(2024)

        assert result is not None
        assert len(result) == 1
        assert result[0].name == "New Year's Day"

    def test_cache_miss(self):
        """Test cache miss for uncached year."""
        cache = HolidayCache()
        result = cache.get(2099)
        assert result is None


class TestFormatHolidays:
    """Tests for holiday formatting."""

    def test_format_single_holiday(self):
        """Test formatting a single holiday."""
        holidays = [
            Holiday(
                date="2024-01-01",
                name="New Year's Day",
                local_name="New Year's Day",
            )
        ]

        result = format_holidays_for_llm(holidays)

        assert "US Federal Holidays:" in result
        assert "New Year's Day" in result
        assert "January 01, 2024" in result

    def test_format_multiple_holidays(self):
        """Test formatting multiple holidays."""
        holidays = [
            Holiday(date="2024-01-01", name="New Year's Day", local_name="New Year's Day"),
            Holiday(date="2024-07-04", name="Independence Day", local_name="Independence Day"),
        ]

        result = format_holidays_for_llm(holidays)

        assert "New Year's Day" in result
        assert "Independence Day" in result

    def test_format_empty_list(self):
        """Test formatting empty holiday list."""
        result = format_holidays_for_llm([])
        assert "No holidays found" in result


class TestHolidayFunctions:
    """Tests for holiday lookup functions."""

    @pytest.fixture
    def mock_holidays(self):
        """Sample holidays for testing."""
        return [
            Holiday(date="2024-01-01", name="New Year's Day", local_name="New Year's Day"),
            Holiday(date="2024-01-15", name="Martin Luther King Jr. Day", local_name="MLK Day"),
            Holiday(date="2024-07-04", name="Independence Day", local_name="Independence Day"),
            Holiday(date="2024-12-25", name="Christmas Day", local_name="Christmas Day"),
        ]

    @pytest.mark.asyncio
    async def test_get_us_holidays(self, mock_holidays):
        """Test getting US holidays."""
        with patch("src.tools.holidays.fetch_holidays_from_api", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = mock_holidays

            result = await get_us_holidays(2024)

            assert len(result) == 4
            assert result[0].name == "New Year's Day"

    @pytest.mark.asyncio
    async def test_is_federal_holiday_true(self, mock_holidays):
        """Test checking a federal holiday."""
        with patch("src.tools.holidays.get_us_holidays", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_holidays

            result = await is_federal_holiday(date(2024, 1, 1))

            assert result["is_holiday"] is True
            assert result["holiday_name"] == "New Year's Day"

    @pytest.mark.asyncio
    async def test_is_federal_holiday_false(self, mock_holidays):
        """Test checking a non-holiday."""
        with patch("src.tools.holidays.get_us_holidays", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_holidays

            result = await is_federal_holiday(date(2024, 3, 15))

            assert result["is_holiday"] is False
            assert result["holiday_name"] is None

    @pytest.mark.asyncio
    async def test_get_next_business_day(self, mock_holidays):
        """Test getting next business day."""
        with patch("src.tools.holidays.get_us_holidays", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_holidays

            result = await get_next_business_day(date(2024, 1, 1))

            assert "next_business_day" in result
            assert "days_until" in result


class TestHolidaysTool:
    """Tests for the LangChain tool wrapper."""

    @pytest.mark.asyncio
    async def test_holidays_tool_basic(self):
        """Test basic tool invocation."""
        with patch("src.tools.holidays.get_us_holidays", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = [
                Holiday(date="2024-01-01", name="New Year's Day", local_name="New Year's Day")
            ]

            from src.tools.holidays import HolidaysTool

            result = await HolidaysTool.ainvoke({"year": 2024, "check_next_business_day": False})

            assert "New Year's Day" in result

    @pytest.mark.asyncio
    async def test_holidays_tool_with_business_day(self):
        """Test tool with business day calculation."""
        with patch("src.tools.holidays.get_us_holidays", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = [
                Holiday(date="2024-01-01", name="New Year's Day", local_name="New Year's Day")
            ]

            from src.tools.holidays import HolidaysTool

            result = await HolidaysTool.ainvoke({"year": 2024, "check_next_business_day": True})

            assert "Next Business Day Information" in result
