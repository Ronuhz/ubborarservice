"""Deterministic feed and protocol tests for the optional MCP package."""

import sys
import unittest

try:
    import ubb_orar_mcp
except ImportError:
    raise unittest.SkipTest("Install the optional MCP package to run MCP tests")

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ubb_orar_mcp.client import FeedClient, FeedError, MAX_BYTES
from ubb_orar_mcp.server import create_server

CATALOG = {"version": 1, "generatedAt": "2026-01-01T00:00:00Z", "academicYears": ["2025-2026"],
           "programs": [{"id": "info", "title": "Informatică", "years": [{"year": 1, "groups": [911]}]}]}


def entry(scope=None, formation=None, frequency="weekly", standard=True):
    result = {"course": "Rețele", "frequency": frequency, "time": "12–14", "type": "lab", "room": "lambda", "instructor": "Name"}
    if scope:
        result["audience"] = {"scope": scope, "formation": formation, "isStandard": standard}
    return result


class FeedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.calls = []
        self.feeds = {
            "/catalog.json": CATALOG,
            "/2025-2026/info/y1/g911.json": {"version": 2, "generatedAt": "2026-01-01T00:00:00Z", "days": [
                {"day": "monday", "entries": [entry("cohort", "IE1"), entry("group", "911", standard=False),
                    entry("unknown"), entry(), entry("subgroup", "911/1", "week1"), entry("subgroup", "911/2", "week2")]},
                {"day": "tuesday", "entries": []}]},
            "/rooms.json": {"rooms": [{"code": "lambda", "address": "Clădirea Mathematica"}]},
            "/academic-calendar.json": {"version": 1},
        }

        def respond(request):
            self.calls.append(request.url.path)
            if request.url.path not in self.feeds:
                return httpx.Response(404)
            return httpx.Response(200, json=self.feeds[request.url.path])

        self.client = FeedClient("https://example.test", transport=httpx.MockTransport(respond))

    async def test_discovery_normalization_and_cache_isolation(self):
        result = await self.client.catalog("INFORMATICA")
        self.assertEqual(len(result["data"]["programs"]), 1)
        result["data"]["programs"].clear()
        self.assertEqual(len((await self.client.catalog())["data"]["programs"]), 1)
        self.assertEqual(self.calls, ["/catalog.json"])
        self.assertEqual((await self.client.catalog("missing"))["data"]["programs"], [])

    async def test_filters_retain_shared_unknown_legacy_nonstandard(self):
        result = await self.client.timetable("2025-2026", "info", 1, 911, day="monday", week="week1", subgroup=1, course="RETELE")
        self.assertEqual(len(result["data"]["days"]), 1)
        self.assertEqual(len(result["data"]["days"][0]["entries"]), 5)
        self.assertFalse(result["data"]["days"][0]["entries"][1]["audience"]["isStandard"])
        original = await self.client.timetable("2025-2026", "info", 1, 911)
        self.assertEqual(len(original["data"]["days"][0]["entries"]), 6)
        self.assertEqual(result["data"]["generatedAt"], "2026-01-01T00:00:00Z")
        self.assertTrue(result["sourceUrl"].endswith("g911.json"))

    async def test_invalid_selection_never_fetches_path(self):
        for args in [("2024-2025", "info", 1, 911), ("2025-2026", "../rooms", 1, 911), ("2025-2026", "info", 2, 911), ("2025-2026", "info", 1, 999)]:
            with self.assertRaises(FeedError):
                await self.client.timetable(*args)
        self.assertEqual(self.calls, ["/catalog.json"])

    async def test_room_search(self):
        self.assertEqual(len((await self.client.rooms("CLADIREA"))["data"]["rooms"]), 1)
        self.assertEqual((await self.client.rooms("missing"))["data"]["rooms"], [])

    async def test_feed_failures(self):
        for response in [httpx.Response(404), httpx.Response(200, text="not json"), httpx.Response(200, json=[]), httpx.Response(200, content=b"x" * (MAX_BYTES + 1))]:
            client = FeedClient(transport=httpx.MockTransport(lambda request: response))
            with self.assertRaises(FeedError):
                await client.catalog()
        def timeout(request):
            raise httpx.ReadTimeout("timeout")
        with self.assertRaises(FeedError):
            await FeedClient(transport=httpx.MockTransport(timeout)).catalog()

    async def test_mcp_validation_and_errors(self):
        server = create_server(self.client)
        result = await server.call_tool("get_timetable", {"academic_year": "2025-2026", "program_id": "info", "year": 1, "group": 911})
        self.assertIn("sourceUrl", str(result))
        for extra in [{"day": "sunday"}, {"week": "odd"}, {"subgroup": 0}]:
            with self.assertRaises(Exception):
                await server.call_tool("get_timetable", {"academic_year": "2025-2026", "program_id": "info", "year": 1, "group": 911, **extra})
        with self.assertRaises(Exception):
            await server.call_tool("get_timetable", {"academic_year": "wrong", "program_id": "info", "year": 1, "group": 911})

    async def test_http_protocol_and_host_protection(self):
        server = create_server(self.client)
        app = server.streamable_http_app()
        headers = {"Accept": "application/json, text/event-stream"}
        async with server.session_manager.run():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost", headers=headers) as client:
                health = await client.get("/healthz")
                self.assertEqual(health.status_code, 200)
                self.assertEqual(health.json(), {"status": "ok"})
                self.assertEqual(self.calls, [])
                initialized = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                    "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}})
                self.assertEqual(initialized.status_code, 200)
                self.assertEqual(initialized.json()["result"]["serverInfo"]["name"], "UBB Orar")
                result = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "get_catalog", "arguments": {}}})
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json()["result"]["structuredContent"]["data"], CATALOG)
                blocked = await client.post("/mcp", headers={"Host": "untrusted.example"}, json={})
                self.assertEqual(blocked.status_code, 421)


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_handshake_discovery_and_resource(self):
        params = StdioServerParameters(command=sys.executable, args=["-m", "ubb_orar_mcp.server"])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                result = await session.initialize()
                self.assertEqual(result.serverInfo.name, "UBB Orar")
                tools = (await session.list_tools()).tools
                self.assertEqual({t.name for t in tools}, {"get_catalog", "get_timetable", "lookup_rooms", "get_academic_calendar"})
                self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
                self.assertTrue(all("sourceUrl" in t.outputSchema["properties"] for t in tools))
                guide = await session.read_resource("ubb-orar://guide")
                self.assertIn("Europe/Bucharest", guide.contents[0].text)
                invalid = await session.call_tool("get_timetable", {"day": "sunday"})
                self.assertTrue(invalid.isError)
