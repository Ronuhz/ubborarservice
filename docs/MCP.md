# UBB Orar for agents

Ask an agent “What classes does my group have on Monday?” or “Where is room lambda?”
The read-only MCP server discovers programs and groups, queries recurring timetables,
looks up room addresses, and reads the academic calendar from the same public feeds as the app.
No API key or scraping pipeline is needed. Python 3.11+ is required; Node.js is used only by the universal installers.

## Hosted MCP endpoint

```text
https://ubb-orar-mcp.onrender.com/mcp
```

In ChatGPT's custom MCP connector settings, use this URL with no authentication.
For supported coding agents, connect to the hosted service with the universal installer:

```bash
npx -y add-mcp https://ubb-orar-mcp.onrender.com/mcp --transport http --name ubb-orar --agent codex --global --yes
```

This runs on Render's free plan in Frankfurt. The instance can sleep when idle;
retry the first request if waking it takes longer than your client's timeout.
The server exposes public, read-only data. It does not send reminders or process events.

## Run locally with universal CLIs

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first, then:

```bash
# Local stdio server; starts on demand and reads the public GitHub Pages feeds.
npx -y add-mcp 'uvx --from git+https://github.com/Ronuhz/ubborarservice ubb-orar-mcp' --name ubb-orar --agent codex --global --yes

# Matching Agent Skills, discovered directly from this repository.
npx -y skills add Ronuhz/ubborarservice --skill ubb-orar-timetable ubb-orar-campus --agent codex --global --yes
```

Replace `codex` with your client (for example `claude-code` or `cursor`), or use
`add-mcp list-agents` and `skills --help` for supported clients. The installers write
client configuration; restart/reload the client to discover new tools and skills.
For reproducible deployments pin the Git source to a reviewed commit using `git+https://...@<sha>`.

From a checkout, install the current code instead of the remote default branch:

```bash
uv sync
npx -y add-mcp "uv run --directory $PWD ubb-orar-mcp" --name ubb-orar --agent codex --global --yes
npx -y skills add ./ --skill ubb-orar-timetable ubb-orar-campus --agent codex --global --yes
```

## ChatGPT and other remote MCP clients

Clients that require a remote URL cannot launch a local stdio process. Deploy the
server on a persistent HTTPS host, then connect its `/mcp` endpoint through the
client's MCP settings. GitHub Pages hosts the JSON feeds only; it cannot execute MCP.

```bash
uv run ubb-orar-mcp --transport streamable-http --host 0.0.0.0 --port 3000 \
  --allowed-host YOUR-HOST --allowed-origin https://YOUR-HOST
# After deploying behind HTTPS, use the actual deployed URL:
npx -y add-mcp https://YOUR-HOST/mcp --transport http --name ubb-orar --agent codex --yes
```

Local HTTP defaults to loopback. The server exposes public, read-only data and has
no built-in authentication. Put authentication/rate limiting at your hosting layer
as needed; preserve the MCP SDK's DNS-rebinding protections. Configure the reverse
proxy and `--allowed-host` / `--allowed-origin` for the specific deployment. HTTP is stateless and returns JSON, so no sticky sessions are required. Never treat a Cloud
workspace preview URL as a permanent public MCP deployment.

## Render free deployment

The checked-in `render.yaml` provisions one Python web service on the **free**
plan, with no paid databases or disks. It installs this package, starts HTTP MCP
on Render's assigned port, and allows only the Render hostname/origin plus loopback.
`GET /healthz` reports process liveness without fetching upstream feeds.

Connect the repository in Render and use **New → Blueprint** to review and deploy
the configuration. Choose a branch containing the MCP package and `render.yaml`
(the feature branch works before merge). Automatic deploys are disabled; deploy
reviewed revisions explicitly. No secrets or API keys are needed by the service.

The deployed client connection URL is `https://ubb-orar-mcp.onrender.com/mcp`.
The free instance can sleep when idle, so the first connection may need a retry
while it wakes. Continuous reminders or event processing need a separate scheduler.

## Tools

| Tool | Purpose | Optional filters |
| --- | --- | --- |
| `get_catalog` | Discover academic years, program IDs, study years, groups | Program title/ID substring `query` |
| `get_timetable` | Read a discovered academic year/program/year/group | `day`, `week`, `subgroup`, `course` |
| `lookup_rooms` | Look up room codes and addresses | Code/address substring `query` |
| `get_academic_calendar` | Read teaching, exam, and vacation periods | None |

Every result includes `sourceUrl` and the feed's data with its original metadata.
`get_timetable` also echoes its filters. Program, course, and room searches ignore
case and diacritics. Feed requests time out after 20 seconds, reject responses over
5 MiB, and cache successful responses in memory for five minutes. Failed requests
are reported as MCP tool errors. There is no stale-on-error fallback.

The resource `ubb-orar://guide` explains interpretation. All tools advertise read-only
annotations. Tools take identifiers, never arbitrary fetch URLs. Operators may point
the entire service at another HTTP(S) feed root with `UBB_ORAR_BASE_URL`.

## Correct schedule answers

Discover IDs first. The catalog aggregates groups across academic years; a combination
may still have an unpublished feed, reported as an error. Week filters include weekly
activities. Subgroup filters retain cohort/group/unknown and legacy entries. Non-standard
audiences remain visible. With no filters, all recurring entries are returned.

Times belong to Europe/Bucharest. `week1`/`week2` mean alternating teaching weeks,
not ISO week parity. Check the academic calendar before answering date-specific
questions; when uncertain, show both patterns. Empty feeds do not prove that no
classes exist. Always cite the returned feed and distinguish `generatedAt` from
`lastUpdatedAtSource`. These tools do not create calendar events or report room occupancy.

## Development

```bash
uv pip install --python .venv/bin/python -e . -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
```

MCP tests use deterministic mock feeds and an actual SDK stdio handshake. The
scraper and publication workflow remain independent of the optional MCP runtime.
