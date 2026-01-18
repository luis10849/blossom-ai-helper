"""US Federal Holidays tool using Nager.Date API."""

from __future__ import annotations

import logging
from datetime import date, datetime
from functools import lru_cache
from typing import Any, Optional, List

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from src.config import get_settings

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 3600


class Holiday(BaseModel):
    """Represents a US federal holiday."""

    date: str
    name: str
    local_name: str
    is_fixed: bool = False
    is_global: bool = True


class HolidayCache:
    """Simple in-memory cache for holiday data."""

    def __init__(self):
        self._cache: dict[int, tuple[list[Holiday], float]] = {}

    def get(self, year: int) -> list[Holiday] | None:
        """Get cached holidays for a year."""
        if year in self._cache:
            holidays, timestamp = self._cache[year]
            if (datetime.now().timestamp() - timestamp) < CACHE_TTL_SECONDS:
                return holidays
            del self._cache[year]
        return None

    def set(self, year: int, holidays: list[Holiday]) -> None:
        """Cache holidays for a year."""
        self._cache[year] = (holidays, datetime.now().timestamp())


_holiday_cache = HolidayCache()


async def fetch_holidays_from_api(year: int) -> list[Holiday]:
    """Fetch holidays from Nager.Date API."""
    settings = get_settings()
    url = f"{settings.holidays_api_url}/PublicHolidays/{year}/{settings.holidays_country_code}"

    logger.info(f"Fetching holidays from {url}")

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()

    holidays = []
    for item in data:
        if item.get("global", True):
            holidays.append(
                Holiday(
                    date=item["date"],
                    name=item["name"],
                    local_name=item.get("localName", item["name"]),
                    is_fixed=item.get("fixed", False),
                    is_global=item.get("global", True),
                )
            )

    logger.info(f"Fetched {len(holidays)} federal holidays for {year}")
    return holidays


async def get_us_holidays(year: int | None = None) -> list[Holiday]:
    """Get US federal holidays for a given year."""
    year = year or date.today().year

    cached = _holiday_cache.get(year)
    if cached:
        logger.debug(f"Using cached holidays for {year}")
        return cached

    try:
        holidays = await fetch_holidays_from_api(year)
        _holiday_cache.set(year, holidays)
        return holidays
    except httpx.HTTPError as e:
        logger.error(f"Error fetching holidays: {e}")
        raise


async def get_next_business_day(from_date: date | None = None) -> dict[str, Any]:
    """Calculate the next business day, accounting for weekends and holidays."""
    from_date = from_date or date.today()

    holidays = await get_us_holidays(from_date.year)
    holiday_dates = {datetime.strptime(h.date, "%Y-%m-%d").date() for h in holidays}

    next_year_holidays = await get_us_holidays(from_date.year + 1)
    holiday_dates.update(
        {datetime.strptime(h.date, "%Y-%m-%d").date() for h in next_year_holidays}
    )

    current = from_date
    days_skipped = 0
    skipped_holidays = []

    from datetime import timedelta

    while True:
        current += timedelta(days=1)
        days_skipped += 1

        if current.weekday() >= 5:
            continue

        if current in holiday_dates:
            matching_holiday = next(
                (h for h in holidays + next_year_holidays if h.date == current.isoformat()),
                None,
            )
            if matching_holiday:
                skipped_holidays.append(matching_holiday.name)
            continue

        break

    return {
        "from_date": from_date.isoformat(),
        "next_business_day": current.isoformat(),
        "days_until": days_skipped,
        "skipped_holidays": skipped_holidays,
        "is_weekend_today": from_date.weekday() >= 5,
    }


async def is_federal_holiday(check_date: date | None = None) -> dict[str, Any]:
    """Check if a given date is a US federal holiday."""
    check_date = check_date or date.today()

    holidays = await get_us_holidays(check_date.year)

    for holiday in holidays:
        if holiday.date == check_date.isoformat():
            return {
                "date": check_date.isoformat(),
                "is_holiday": True,
                "holiday_name": holiday.name,
            }

    return {
        "date": check_date.isoformat(),
        "is_holiday": False,
        "holiday_name": None,
    }


def format_holidays_for_llm(holidays: list[Holiday]) -> str:
    """Format holiday list for LLM consumption."""
    if not holidays:
        return "No holidays found."

    lines = ["US Federal Holidays:", ""]
    for h in holidays:
        date_obj = datetime.strptime(h.date, "%Y-%m-%d")
        formatted_date = date_obj.strftime("%B %d, %Y (%A)")
        lines.append(f"- {h.name}: {formatted_date}")

    return "\n".join(lines)


class HolidaysInput(BaseModel):
    """Input schema for the holidays tool."""

    year: int | None = Field(
        default=None,
        description="The year to get holidays for. Defaults to current year.",
    )
    check_next_business_day: bool = Field(
        default=False,
        description="If True, also calculate the next business day from today.",
    )


@tool(args_schema=HolidaysInput)
async def HolidaysTool(
    year: int | None = None,
    check_next_business_day: bool = False,
) -> str:
    """Get US federal holidays and business day information.

    Use this tool when:
    - User asks about federal holidays
    - User needs to know when their request will be processed
    - User asks about business days or bank hours
    - User mentions holidays in context of timing

    Args:
        year: The year to get holidays for. Defaults to current year.
        check_next_business_day: If True, includes next business day calculation.

    Returns:
        Formatted string with holiday information.
    """
    try:
        year = year or date.today().year
        holidays = await get_us_holidays(year)
        result_parts = [format_holidays_for_llm(holidays)]

        if check_next_business_day:
            next_bd = await get_next_business_day()
            result_parts.append("")
            result_parts.append("Next Business Day Information:")
            result_parts.append(f"- Today: {next_bd['from_date']}")
            result_parts.append(f"- Next business day: {next_bd['next_business_day']}")
            result_parts.append(f"- Days until: {next_bd['days_until']}")
            if next_bd["skipped_holidays"]:
                result_parts.append(
                    f"- Holidays skipped: {', '.join(next_bd['skipped_holidays'])}"
                )

        return "\n".join(result_parts)

    except Exception as e:
        logger.error(f"Error in HolidaysTool: {e}")
        return f"Unable to retrieve holiday information: {str(e)}"
