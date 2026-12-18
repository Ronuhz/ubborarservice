"""MCP transports and typed tools; stdout is reserved for stdio JSON-RPC."""

import argparse
import os
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse

from .client import DEFAULT_BASE_URL, FeedClient


class FeedResult(BaseModel):
    """Published data and its source, with any applied timetable filters."""

    sourceUrl: str
    data: dict[str, Any]
    filters: dict[str, Any] | None = None


INSTRUCTIONS = """Read-only UBB FMI timetable service. Discover identifiers with get_catalog first.
Report sourceUrl and freshness timestamps. Times are local to Europe/Bucharest.
week1/week2 are teaching-week alternation, not ISO calendar-week parity. Ask for the
teaching week when uncertain. Preserve unknown audience entries and non-standard
activities. A recurring timetable does not guarantee a class runs on a given date;
check get_academic_calendar for holidays. Empty results are not proof of no classes."""


def create_server(client=None, *, host="127.0.0.1", port=3000, allowed_hosts=(), allowed_origins=()):
    feed = client or FeedClient(os.environ.get("UBB_ORAR_BASE_URL", DEFAULT_BASE_URL))
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["127.0.0.1", "127.0.0.1:*", "localhost", "localhost:*", "[::1]", "[::1]:*", *allowed_hosts],
        allowed_origins=["http://127.0.0.1", "http://127.0.0.1:*", "http://localhost", "http://localhost:*", "http://[::1]", "http://[::1]:*", *allowed_origins],
    )
    mcp = FastMCP("UBB Orar", instructions=INSTRUCTIONS, host=host, port=port,
                  stateless_http=True, json_response=True, transport_security=security)
    annotations = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True}

    @mcp.tool(annotations=annotations)
    async def get_catalog(query: str = "") -> FeedResult:
        """Discover academic years, program IDs, study years and groups. Optional case/diacritic-insensitive program title/ID substring; empty query lists all. Catalog groups are not guaranteed to exist in every academic year."""
        return FeedResult.model_validate(await feed.catalog(query))

    @mcp.tool(annotations=annotations)
    async def get_timetable(
        academic_year: str,
        program_id: str,
        year: Annotated[int, Field(ge=1)],
        group: Annotated[int, Field(ge=1)],
        day: Literal["monday", "tuesday", "wednesday", "thursday", "friday"] | None = None,
        week: Literal["week1", "week2"] | None = None,
        subgroup: Annotated[int, Field(ge=1)] | None = None,
        course: str | None = None,
    ) -> FeedResult:
        """Read a group's recurring schedule using IDs from get_catalog. Optional weekday, alternating teaching week (also includes weekly entries), subgroup number, and course substring. Subgroup filtering keeps cohort/group/unknown and legacy v1 entries. Omit week/subgroup to show both. Keeps source times, audience metadata, and freshness timestamps."""
        return FeedResult.model_validate(await feed.timetable(
            academic_year, program_id, year, group, day=day, week=week, subgroup=subgroup, course=course))

    @mcp.tool(annotations=annotations)
    async def lookup_rooms(query: str = "") -> FeedResult:
        """Find public room codes and building addresses by case/diacritic-insensitive substring. Empty query lists all rooms. Does not report live availability or occupancy."""
        return FeedResult.model_validate(await feed.rooms(query))

    @mcp.tool(annotations=annotations)
    async def get_academic_calendar() -> FeedResult:
        """Read teaching periods, vacations, and academic-calendar rules. Select the appropriate language and terminal-year calendar. Do not infer teaching-week alternation from ISO week numbers."""
        return FeedResult.model_validate(await feed.fetch("academic-calendar.json"))

    @mcp.resource("ubb-orar://guide")
    def guide() -> str:
        """How to interpret UBB FMI timetable results."""
        return INSTRUCTIONS

    @mcp.custom_route("/healthz", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        """Liveness only: never fetch upstream feeds or wake a scrape pipeline."""
        return JSONResponse({"status": "ok"})

    return mcp


def main():
    parser = argparse.ArgumentParser(description="UBB FMI read-only timetable MCP server")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--allowed-host", action="append", default=[], help="Additional HTTP Host (repeatable), e.g. orar.example.com")
    parser.add_argument("--allowed-origin", action="append", default=[], help="Additional browser Origin (repeatable), e.g. https://orar.example.com")
    args = parser.parse_args()
    create_server(host=args.host, port=args.port, allowed_hosts=args.allowed_host, allowed_origins=args.allowed_origin).run(transport=args.transport)


if __name__ == "__main__":
    main()
