#!/usr/bin/env python3
"""MCP Server exposing the US Federal Holidays tool.

This server implements the Model Context Protocol (MCP) to expose
holiday-related functionality as tools that can be used by AI assistants.

Usage:
    python -m src.mcp.holidays_server

The server uses stdio for communication with MCP clients.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from datetime import date, datetime, timedelta
from typing import Any, Optional

import httpx

from src.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HolidaysMCPServer:
    """MCP Server for US Federal Holidays."""

    def __init__(self):
        self.settings = get_settings()
        self._holidays_cache: dict[int, list[dict]] = {}

    async def get_holidays(self, year: Optional[int] = None) -> list[dict]:
        """Fetch US federal holidays for a given year."""
        if year is None:
            year = date.today().year

        if year in self._holidays_cache:
            return self._holidays_cache[year]

        url = f"{self.settings.holidays_api_url}/PublicHolidays/{year}/{self.settings.holidays_country_code}"

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, timeout=10.0)
                response.raise_for_status()
                holidays = response.json()

                # Filter to federal holidays only
                federal_holidays = [
                    {
                        "date": h["date"],
                        "name": h["localName"],
                        "type": "Federal Holiday" if h.get("global", True) else "State Holiday",
                    }
                    for h in holidays
                    if h.get("global", True) or h.get("types", []) == ["Public"]
                ]

                self._holidays_cache[year] = federal_holidays
                return federal_holidays

            except Exception as e:
                logger.error(f"Error fetching holidays: {e}")
                return []

    async def get_next_business_day(self, from_date: Optional[str] = None) -> dict:
        """Calculate the next business day, accounting for weekends and holidays."""
        if from_date:
            current = datetime.strptime(from_date, "%Y-%m-%d").date()
        else:
            current = date.today()

        year = current.year
        holidays = await self.get_holidays(year)
        holiday_dates = {h["date"] for h in holidays}

        # Also get next year's holidays in case we cross year boundary
        next_year_holidays = await self.get_holidays(year + 1)
        holiday_dates.update(h["date"] for h in next_year_holidays)

        # Find next business day
        check_date = current + timedelta(days=1)
        while True:
            date_str = check_date.strftime("%Y-%m-%d")

            # Check if weekend
            if check_date.weekday() >= 5:  # Saturday = 5, Sunday = 6
                check_date += timedelta(days=1)
                continue

            # Check if holiday
            if date_str in holiday_dates:
                check_date += timedelta(days=1)
                continue

            # It's a business day
            break

        return {
            "from_date": current.strftime("%Y-%m-%d"),
            "next_business_day": check_date.strftime("%Y-%m-%d"),
            "days_until": (check_date - current).days,
            "is_today_business_day": current.weekday() < 5 and current.strftime("%Y-%m-%d") not in holiday_dates,
        }

    async def check_if_holiday(self, check_date: Optional[str] = None) -> dict:
        """Check if a specific date is a US federal holiday."""
        if check_date:
            target = datetime.strptime(check_date, "%Y-%m-%d").date()
        else:
            target = date.today()

        holidays = await self.get_holidays(target.year)
        date_str = target.strftime("%Y-%m-%d")

        for holiday in holidays:
            if holiday["date"] == date_str:
                return {
                    "date": date_str,
                    "is_holiday": True,
                    "holiday_name": holiday["name"],
                    "is_weekend": target.weekday() >= 5,
                }

        return {
            "date": date_str,
            "is_holiday": False,
            "holiday_name": None,
            "is_weekend": target.weekday() >= 5,
        }

    def get_tools_schema(self) -> list[dict]:
        """Return the MCP tools schema."""
        return [
            {
                "name": "get_us_holidays",
                "description": "Get a list of US federal holidays for a given year",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "year": {
                            "type": "integer",
                            "description": "The year to get holidays for (defaults to current year)",
                        }
                    },
                },
            },
            {
                "name": "get_next_business_day",
                "description": "Calculate the next business day, accounting for weekends and US federal holidays",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "from_date": {
                            "type": "string",
                            "description": "The date to calculate from in YYYY-MM-DD format (defaults to today)",
                        }
                    },
                },
            },
            {
                "name": "check_if_holiday",
                "description": "Check if a specific date is a US federal holiday",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "The date to check in YYYY-MM-DD format (defaults to today)",
                        }
                    },
                },
            },
        ]

    async def handle_tool_call(self, tool_name: str, arguments: dict) -> Any:
        """Handle a tool call and return the result."""
        if tool_name == "get_us_holidays":
            return await self.get_holidays(arguments.get("year"))
        elif tool_name == "get_next_business_day":
            return await self.get_next_business_day(arguments.get("from_date"))
        elif tool_name == "check_if_holiday":
            return await self.check_if_holiday(arguments.get("date"))
        else:
            raise ValueError(f"Unknown tool: {tool_name}")


async def handle_message(server: HolidaysMCPServer, message: dict) -> dict:
    """Handle an MCP message and return a response."""
    method = message.get("method")
    msg_id = message.get("id")
    params = message.get("params", {})

    try:
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {
                        "name": "blossom-holidays-mcp",
                        "version": "0.1.0",
                    },
                    "capabilities": {
                        "tools": {},
                    },
                },
            }

        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "tools": server.get_tools_schema(),
                },
            }

        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            result = await server.handle_tool_call(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, indent=2),
                        }
                    ],
                },
            }

        else:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {
                    "code": -32601,
                    "message": f"Method not found: {method}",
                },
            }

    except Exception as e:
        logger.error(f"Error handling message: {e}")
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {
                "code": -32000,
                "message": str(e),
            },
        }


async def run_server():
    """Run the MCP server using stdio."""
    server = HolidaysMCPServer()
    logger.info("Starting Blossom Holidays MCP Server...")

    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

    while True:
        try:
            line = await reader.readline()
            if not line:
                break

            message = json.loads(line.decode())
            response = await handle_message(server, message)

            response_bytes = (json.dumps(response) + "\n").encode()
            writer.write(response_bytes)
            await writer.drain()

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON: {e}")
        except Exception as e:
            logger.error(f"Server error: {e}")
            break


def main():
    """Entry point for the MCP server."""
    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        logger.info("Server stopped")


if __name__ == "__main__":
    main()
