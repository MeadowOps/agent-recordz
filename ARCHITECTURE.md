# Architecture

```
Your environment (laptop, CI, server)
  AI agent (Playwright or any Python code)
      |
      v
  AgentRecordz SDK  (packages/sdk-python)
      |-- Playwright interceptor: wraps Page and Locator actions
      |-- recorder: builds the trace, redacts sensitive input
      |-- exporter: .agentrecordz/runs/<run_id>/
      |       trace.json
      |       screenshots/step_NNN.webp
      |
      |-- `agentrecordz view`: local player on 127.0.0.1
      |-- `agentrecordz export`: self-contained .html or .zip
      |
      v
Local Web Player  (apps/web-player, optional)
      GET  /api/runs/<run_id>/<file>   reads local trace.json and screenshots
      /v/<run_id>                      two-pane replay
```

## Coding agents (MCP)

```
Claude Code / Codex / Antigravity  --MCP over stdio-->  agentrecordz.mcp_server
                                                            |  one Playwright browser
                                                            v
                                                       the same recorder as the SDK
```

The agent reads pages as accessibility snapshots with element refs and acts through
the server's tools. The server saves after every step.

## Design notes

- Screenshots are converted to WebP (quality 72) to keep bundles small.
- Click-like actions are captured *before* they run, so the cursor position matches
  the frame. Other actions are captured after. A `final_state` frame is added at the end.
- Screenshots are taken synchronously on the agent's thread (Playwright objects
  cannot be used from another thread).
- A recording error never replaces the agent's own exception.

## `trace.json` (version 1.0.0)

The authoritative definition is `packages/sdk-python/agentrecordz/schema.py`;
`apps/web-player/src/lib/types.ts` mirrors it.

```json
{
  "version": "1.0.0",
  "run_id": "run_3f9a1c2b7d",
  "task_name": "Download invoice",
  "framework": "playwright",
  "status": "success",
  "started_at": "2026-01-15T10:00:00Z",
  "ended_at": "2026-01-15T10:00:14Z",
  "duration_ms": 14200,
  "tags": [],
  "steps": [
    {
      "step_index": 0,
      "timestamp_ms": 4850,
      "type": "click",
      "thought": null,
      "action": { "name": "click", "selector": "button#download", "coordinates": { "x": 842, "y": 315 } },
      "tool_call": null,
      "visual": {
        "screenshot_file": "screenshots/step_000.webp",
        "viewport": { "width": 1280, "height": 720 },
        "cursor": { "x": 842, "y": 315 }
      },
      "metadata": null
    }
  ],
  "error_message": null
}
```

Step types: `navigation`, `click`, `fill`, `press`, `scroll`, `select`, `hover`,
`thought`, `tool_call`, `error`, `custom`. A failed action keeps its type and has
`metadata.error`.

## Setup, launcher and export

- **`agentrecordz setup <agent>`** (`setup_agents.py`) writes each agent's MCP config
  (`.mcp.json`, `.codex/config.toml`, `.agents/mcp_config.json`), the
  `record-browser-session` skill (`assets/SKILL.md`) and, with `--always`, a rule block
  (`assets/RULE.md`) between `agentrecordz:start/end` markers in `CLAUDE.md` / `AGENTS.md`.
  Existing files are merged and backed up as `.bak`.
- **Auto-start:** the MCP server starts a recording on the first browser tool call; saving
  happens after every step, and on shutdown.
- **`agentrecordz export`** writes a single HTML file (screenshots embedded as data URIs) or a zip
  containing only `trace.json` and `screenshots/step_*`. Imports use the same allowlist.
- **`agentrecordz doctor`** checks Python, Playwright, Chromium, the MCP library and agent configs.
- **`bin/agentrecordz.js`** is the `npx` entry point. It finds Python 3.10+, creates a private venv in
  `~/.agentrecordz/venv`, installs the SDK with the `mcp` extra and Chromium, then runs
  `python -m agentrecordz <args>`.
