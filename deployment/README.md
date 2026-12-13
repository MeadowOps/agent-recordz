# Using AgentRecordz with coding agents

Claude Code, Codex and Antigravity connect to AgentRecordz through an
[MCP](https://modelcontextprotocol.io) server. It gives them browser tools that
record every action, so you can replay what the agent did.

| Agent | Folder |
|---|---|
| Claude Code | [claude-code/](claude-code/) |
| OpenAI Codex | [codex/](codex/) |
| Google Antigravity | [antigravity/](antigravity/) |

## 1. Install (once)

Easiest: `npx agentrecordz doctor` (needs Node 18+ and Python 3.10+; it installs
everything into `~/.agentrecordz/venv`). From a downloaded copy use `npx . doctor`.

Or with Python 3.10+, from the repository root:

```bash
python -m pip install "./packages/sdk-python[mcp]"
python -m playwright install chromium
```

## 2. Connect your agent

In your project folder:

```bash
agentrecordz setup <claude-code|codex|antigravity>
```

(`agentrecordz` = `npx agentrecordz` or `python -m agentrecordz`.)

- `--user` sets it up for all projects, `--dry-run` previews the changes.
- `--always` also adds a rule (`CLAUDE.md` / `AGENTS.md`) telling the agent to
  use the recorded browser for every browser task, so recording starts by itself.
- The full path of the Python that has AgentRecordz is written into the config,
  so do not commit the generated config files.
- Changed files are backed up as `.bak`.

## 3. Use it

Restart the agent and ask, for example:

> Record a browser session: search Wikipedia for "Alan Turing" and tell me when they were born.

Recording starts at the first browser step; with `--always` you do not even need to say "record".
The agent finishes by giving you a replay command (`agentrecordz view ...`).

## What gets recorded

Only what the agent does with the `agentrecordz` tools: navigation, clicks,
typing, screenshots, the reason it gives for each step, and anything it adds with
`log_tool_call`. Its other work (editing files, terminal commands, its private
reasoning, other browser tools) is **not** captured.

## Tools

`start_recording`, `stop_recording`, `browser_navigate`, `browser_snapshot`,
`browser_click`, `browser_type`, `browser_press`, `browser_select`,
`browser_back`, `browser_screenshot`, `log_thought`, `log_tool_call`

## Settings

Add these to the server's `env` in the agent's config:

| Variable | Effect |
|---|---|
| `AGENTRECORDZ_RUNS_DIR` | Where runs are saved (default `~/.agentrecordz/runs`) |
| `AGENTRECORDZ_HEADLESS` | `0` shows the browser window |
| `AGENTRECORDZ_BROWSER_CHANNEL` | `chrome` or `msedge` uses an installed browser |
| `AGENTRECORDZ_ALLOW_FILE_URLS` | `1` lets the agent open `file://` pages |

## Safety

The agent can open any website and act on it. Review its tool calls the same way
you review its shell commands, and read the privacy notes in the main README
before recording signed-in accounts.
