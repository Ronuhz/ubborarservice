"""Bounded, read-only access to the published JSON contracts."""

import copy
import json
import time
import unicodedata
from urllib.parse import quote, urlsplit

import httpx

DEFAULT_BASE_URL = "https://ronuhz.github.io/ubborarservice"
MAX_BYTES = 5 * 1024 * 1024


def normalized(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(c))


class FeedError(ValueError):
    """An actionable error safe to return to an agent."""


class FeedClient:
    def __init__(self, base_url=DEFAULT_BASE_URL, *, transport=None, cache_seconds=300):
        parts = urlsplit(base_url)
        if parts.scheme not in {"http", "https"} or not parts.netloc or parts.query or parts.fragment or parts.username or parts.password:
            raise ValueError("Base URL must be an HTTP(S) URL without credentials, query, or fragment")
        self.base_url = base_url.rstrip("/")
        self.transport = transport
        self.cache_seconds = cache_seconds
        self._cache = {}

    async def fetch(self, path):
        url = f"{self.base_url}/{path}"
        cached = self._cache.get(path)
        if cached and time.monotonic() - cached[0] < self.cache_seconds:
            return copy.deepcopy(cached[1])
        try:
            async with httpx.AsyncClient(timeout=20, transport=self.transport) as client:
                async with client.stream("GET", url, headers={"Accept": "application/json"}) as response:
                    response.raise_for_status()
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise FeedError(f"Feed exceeds the 5 MiB limit: {url}")
            data = json.loads(body)
            if not isinstance(data, dict):
                raise FeedError(f"Expected a JSON object from {url}")
        except httpx.HTTPStatusError as exc:
            raise FeedError(f"Feed returned HTTP {exc.response.status_code}: {url}. Rediscover via get_catalog; data may not be published yet.") from exc
        except (httpx.RequestError, ValueError) as exc:
            if isinstance(exc, FeedError):
                raise
            raise FeedError(f"Could not read JSON feed {url}; retry later.") from exc
        result = {"sourceUrl": url, "data": data}
        self._cache[path] = (time.monotonic(), result)
        return copy.deepcopy(result)

    async def catalog(self, query=""):
        result = await self.fetch("catalog.json")
        if query:
            needle = normalized(query)
            result["data"]["programs"] = [p for p in result["data"]["programs"]
                if needle in normalized(p["title"]) or needle in normalized(p["id"])]
        return result

    async def timetable(self, academic_year, program_id, year, group, *, day=None, week=None, subgroup=None, course=None):
        catalog = (await self.catalog())["data"]
        if academic_year not in catalog["academicYears"]:
            raise FeedError("Unknown academic year. Use get_catalog to discover available years.")
        program = next((p for p in catalog["programs"] if p["id"] == program_id), None)
        study_year = next((y for y in program["years"] if y["year"] == year), None) if program else None
        if not study_year or group not in study_year["groups"]:
            raise FeedError("Unknown program/year/group combination. Use get_catalog first.")
        path = f"{quote(academic_year, safe='')}/{quote(program_id, safe='')}/y{year}/g{group}.json"
        result = await self.fetch(path)
        for item in result["data"]["days"]:
            entries = item["entries"]
            if week:
                entries = [e for e in entries if e["frequency"] in {"weekly", week}]
            if subgroup:
                entries = [e for e in entries if e.get("audience", {}).get("scope") != "subgroup"
                           or e["audience"].get("formation") == f"{group}/{subgroup}"]
            if course:
                entries = [e for e in entries if normalized(course) in normalized(e["course"])]
            item["entries"] = entries
        if day:
            result["data"]["days"] = [d for d in result["data"]["days"] if d["day"] == day]
        result["filters"] = {"day": day, "week": week, "subgroup": subgroup, "course": course}
        return result

    async def rooms(self, query=""):
        result = await self.fetch("rooms.json")
        if query:
            needle = normalized(query)
            result["data"]["rooms"] = [r for r in result["data"]["rooms"]
                if needle in normalized(r["code"]) or needle in normalized(r["address"])]
        return result
