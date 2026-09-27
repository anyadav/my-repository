#!/usr/bin/env python3
"""
amar-get-local-time MCP server.

Exposes exactly one tool, get_local_time, which returns the current time
(or a converted time) in any requested IANA timezone, formatted as HH:MM:SS
in 24-hour format.
"""

import os
from datetime import datetime, time as dt_time
from typing import Optional
from zoneinfo import ZoneInfo, available_timezones

from pydantic import BaseModel, Field, ConfigDict
from mcp.server.fastmcp import FastMCP

# Cloud hosts (Render, Railway, Fly.io, ...) inject PORT and expect the
# process to listen on 0.0.0.0. When PORT is absent, this runs as a local
# stdio server for Claude Code / Claude Desktop instead.
_PORT = os.environ.get("PORT")

if _PORT:
    mcp = FastMCP(
        "amar-get-local-time",
        host="0.0.0.0",
        port=int(_PORT),
        stateless_http=True,
    )
else:
    mcp = FastMCP("amar-get-local-time")

# Common non-IANA abbreviations people naturally type, mapped to a
# representative IANA zone. IANA names (e.g. "Asia/Kolkata") always work
# directly and are preferred since they are unambiguous.
TIMEZONE_ALIASES = {
    "IST": "Asia/Kolkata",
    "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles",
    "EST": "America/New_York",
    "EDT": "America/New_York",
    "CST": "America/Chicago",
    "CDT": "America/Chicago",
    "MST": "America/Denver",
    "MDT": "America/Denver",
    "GMT": "UTC",
    "BST": "Europe/London",
    "CET": "Europe/Paris",
    "JST": "Asia/Tokyo",
    "KST": "Asia/Seoul",
    "SGT": "Asia/Singapore",
    "AEST": "Australia/Sydney",
    "AEDT": "Australia/Sydney",
    "HKT": "Asia/Hong_Kong",
    "CEST": "Europe/Paris",
}

VALID_ZONES = available_timezones()


def _resolve_timezone(name: str) -> ZoneInfo:
    """Resolve an IANA zone name or a common abbreviation to a ZoneInfo.

    Raises ValueError with an actionable message if the name can't be resolved.
    """
    candidate = name.strip()
    if candidate in VALID_ZONES:
        return ZoneInfo(candidate)

    alias = TIMEZONE_ALIASES.get(candidate.upper())
    if alias:
        return ZoneInfo(alias)

    raise ValueError(
        f"Unknown timezone '{name}'. Use an IANA timezone name such as "
        "'Asia/Kolkata', 'America/Los_Angeles', 'America/New_York', 'Europe/London', "
        "'UTC', or a common abbreviation such as 'IST', 'PST', 'EST', 'GMT', 'JST'."
    )


def _parse_source_time(source_time: str, source_tz: ZoneInfo) -> datetime:
    """Parse a source time string into an aware datetime in source_tz.

    Accepts a full ISO datetime (e.g. '2026-09-27T15:30:00'), or a bare
    time of day (e.g. '15:30' or '15:30:00'), which is combined with
    today's date in source_tz.
    """
    text = source_time.strip()

    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=source_tz)
        return parsed
    except ValueError:
        pass

    try:
        parsed_time = dt_time.fromisoformat(text)
    except ValueError as e:
        raise ValueError(
            f"Could not parse source_time '{source_time}'. Use 'HH:MM', 'HH:MM:SS', "
            "or a full ISO datetime like '2026-09-27T15:30:00'."
        ) from e

    today = datetime.now(source_tz).date()
    return datetime.combine(today, parsed_time, tzinfo=source_tz)


class GetLocalTimeInput(BaseModel):
    """Input model for the get_local_time tool."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )

    target_timezone: str = Field(
        ...,
        description=(
            "IANA timezone to return the time in (e.g. 'Asia/Kolkata', "
            "'America/Los_Angeles', 'Europe/London'), or a common abbreviation "
            "such as 'IST', 'PST', 'EST', 'GMT', 'JST'."
        ),
        min_length=1,
        max_length=64,
    )
    source_time: Optional[str] = Field(
        default=None,
        description=(
            "Optional time to convert, as 'HH:MM', 'HH:MM:SS', or a full ISO "
            "datetime (e.g. '2026-09-27T15:30:00'). If omitted, the current "
            "time is used."
        ),
        max_length=40,
    )
    source_timezone: Optional[str] = Field(
        default=None,
        description=(
            "IANA timezone (or abbreviation like 'PST') that source_time is "
            "expressed in. Required whenever source_time is provided, unless "
            "source_time is a full ISO datetime that already includes a UTC "
            "offset."
        ),
        max_length=64,
    )


@mcp.tool(
    name="get_local_time",
    annotations={
        "title": "Get Local Time In Timezone",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
async def get_local_time(params: GetLocalTimeInput) -> str:
    """Get the current time, or convert a given time, into a target timezone.

    Returns the time formatted as HH:MM:SS in 24-hour format for the
    requested target_timezone.

    Two modes:
    1. Current time lookup: pass only target_timezone. Returns the current
       time right now in that timezone.
    2. Time conversion: pass target_timezone, source_time, and
       source_timezone to convert a specific time from one timezone into
       another (e.g. "what is 3:30 PM New York time in IST?" ->
       target_timezone="IST", source_time="15:30", source_timezone="America/New_York").

    Args:
        params (GetLocalTimeInput): Validated input parameters containing:
            - target_timezone (str): IANA zone or abbreviation to return the time in
            - source_time (Optional[str]): time to convert, or None for "now"
            - source_timezone (Optional[str]): timezone source_time is expressed in

    Returns:
        str: A line of the form
        "<HH:MM:SS> in <target_timezone> (<date>)"
        or an "Error: ..." message describing what went wrong and how to fix it.

    Examples:
        - "What time is it right now in Tokyo?" -> target_timezone="Asia/Tokyo"
        - "Convert 9am PST to IST" -> target_timezone="IST", source_time="09:00",
          source_timezone="PST"
    """
    try:
        target_tz = _resolve_timezone(params.target_timezone)
    except ValueError as e:
        return f"Error: {e}"

    if params.source_time is None:
        result = datetime.now(target_tz)
    else:
        if params.source_timezone is None:
            try:
                parsed = datetime.fromisoformat(params.source_time.strip())
            except ValueError:
                parsed = None
            if parsed is None or parsed.tzinfo is None:
                return (
                    "Error: source_timezone is required when source_time does not "
                    "include a UTC offset. Provide source_timezone, e.g. 'America/New_York' "
                    "or 'PST'."
                )
            source_dt = parsed
        else:
            try:
                source_tz = _resolve_timezone(params.source_timezone)
            except ValueError as e:
                return f"Error: {e}"
            try:
                source_dt = _parse_source_time(params.source_time, source_tz)
            except ValueError as e:
                return f"Error: {e}"

        result = source_dt.astimezone(target_tz)

    return f"{result.strftime('%H:%M:%S')} in {params.target_timezone} ({result.strftime('%Y-%m-%d')})"


if __name__ == "__main__":
    mcp.run(transport="streamable-http" if _PORT else "stdio")
