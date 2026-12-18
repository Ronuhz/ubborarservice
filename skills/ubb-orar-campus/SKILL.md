---
name: ubb-orar-campus
description: Look up UBB FMI classroom locations and academic teaching or vacation periods using UBB Orar MCP. Use for room codes, building addresses, semester breaks, teaching dates, and academic calendar questions.
---

# UBB FMI rooms and academic calendar

Use `lookup_rooms` and `get_academic_calendar` from the `ubb-orar` MCP. If unavailable, point to docs/MCP.md in the repository to connect it; do not guess an address or date.

## Rooms

- Call `lookup_rooms(query=...)` with a room code or building/address substring. Search is case and diacritic insensitive. Empty query lists the legend.
- Present the exact code and published address. Multiple substring matches require disambiguation; do not silently select one.
- A room code identifies a published location, not current occupancy, a reservation, or accessibility information. Do not claim a room is free based on this tool.
- If a timetable already has `roomAddress`, preserve it; disclose conflicts with the legend rather than silently replacing it. Link `sourceUrl`.

## Academic calendar

- Call `get_academic_calendar` and select the academic year, language, and terminal-year status appropriate to the student. Ask for missing context if it changes the answer.
- Interpret dates in Europe/Bucharest. Distinguish teaching, exams, and vacation periods using the returned fields.
- Do not infer teaching-week alternation from an ISO week number. Use the calendar's published rules only when they establish it; otherwise show both week patterns or ask.
- Quote relevant date ranges and link `sourceUrl`. Report available freshness metadata. Missing data or a failed fetch means unknown, not “no vacation” or “no classes”.
