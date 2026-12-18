---
name: ubb-orar-timetable
description: Find UBB FMI class schedules, courses, instructors, groups, and subgroups using the UBB Orar MCP. Use for questions about orar, today's classes, weekly schedules, labs, or seminars at Babes-Bolyai's Faculty of Mathematics and Computer Science.
---

# UBB FMI timetable

Use the `ubb-orar` MCP tools (`get_catalog`, `get_timetable`, `get_academic_calendar`).
If they are unavailable, explain that the MCP must be connected using the repository's docs/MCP.md. Do not invent a schedule.

1. Call `get_catalog` to discover available academic years and exact program IDs. Use `query` for a program title, language, or ID substring. A group number alone may be ambiguous: inspect the catalog and ask for the missing program/year when needed. Never assume a sample ID or academic year is current.
2. Call `get_timetable` with `academic_year`, `program_id`, `year`, and `group` from discovery. Optional filters: English lowercase `day`, `week` (`week1` or `week2`), integer `subgroup`, and `course` substring. A selected teaching week automatically includes `weekly` activities. Omit week/subgroup to see both and label the alternatives.
3. For “today”, “tomorrow”, or a specific date, resolve the date in Europe/Bucharest and call `get_academic_calendar`. Choose the matching language and terminal/non-terminal study year. Verify whether teaching takes place and whether alternation can be established. Calendar-week odd/even parity does not determine `week1`/`week2`. If uncertain, ask or show both labeled schedules.
4. Display a compact table: day, local time, course, activity, room, instructor, audience, and frequency. Preserve source times (they are text, not timestamps). Translate display labels to the user's language without changing course or instructor names.
5. Retain cohort/group activities and unknown formations when filtering a subgroup. Legacy v1 entries without audience metadata remain visible. `audience.isStandard: false` is informational; never discard these entries solely for that reason.
6. Link the returned `sourceUrl` and report `generatedAt` plus `lastUpdatedAtSource` when present. Distinguish publication time from the upstream update date. On empty results, missing feeds, or errors, state the limitation; do not conclude that there are no classes.

Example: “Orarul grupei mele 911, subgrupa 2, luni” → discover the group/program/year → fetch Monday with subgroup 2 → show both week patterns unless a teaching week is known.

Timetable tools are read-only. Creating reminders, calendar events, or sending messages requires separate tools and the user's request; querying a schedule does not authorize those actions.
