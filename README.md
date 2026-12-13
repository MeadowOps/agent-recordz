<div align="center">

![AgentRecordz: record what your AI agent does, replay every step](docs/images/banner.png)

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
![Node 18+](https://img.shields.io/badge/node-18%2B-green.svg)
![Status: alpha](https://img.shields.io/badge/status-alpha-orange.svg)

</div>

**AgentRecordz is "Loom for AI agents".** It records what an AI agent does in a web browser (a screenshot of every step, clicks, typing, the agent's thoughts and tool calls) and lets you replay it afterwards like a video.

- Everything stays **on your computer**. No account, no cloud, no server to deploy, nothing is uploaded.
- Works with **Claude Code, Codex, Antigravity** and any **Playwright (Python)** script.
- Passwords, card numbers and tokens typed into fields are **never stored**.

![How it works: your agent, AgentRecordz, saved locally, replay](docs/images/how-it-works.png)

![A recorded session being replayed](docs/images/recording.gif)

---

## Contents

1. [Which agents does it work with?](#which-agents-does-it-work-with)
2. [Install](#install)
3. [Quick start: four steps](#quick-start-four-steps)
4. [Cheat sheet: start, save, view, export, share](#cheat-sheet)
5. [Use it with Claude Code](#claude-code)
6. [Use it with Codex](#codex)
7. [Use it with Antigravity](#antigravity)
8. [Use it with Playwright (Python)](#playwright-python)
9. [Command reference](#command-reference)
10. [Where recordings are saved, and settings](#where-recordings-are-saved)
11. [Share a recording](#share-a-recording)
12. [Privacy](#privacy)
13. [Troubleshooting](#troubleshooting)
14. [Limitations](#limitations)
15. [Project layout, contributing, license](#project-layout)

---

## Which agents does it work with?

![Agents supported by AgentRecordz](docs/images/agents.png)

| Agent / tool | How it is recorded | Status |
|---|---|---|
| **Claude Code** (CLI, desktop, IDE extensions) | MCP server + skill (+ optional always-on rule) | **Tested live**: a real session was recorded |
| **Codex** (CLI, IDE extension, app) | MCP server + skill (+ optional rule) | Configuration accepted by the real Codex CLI; no full live session run yet |
| **Antigravity** (app, IDE, CLI) | MCP server + skill (+ optional rule) | Set up following Google's documentation; not yet run |
| **Playwright for Python**, sync and async | Automatic: pass your `page` | **Tested** with real Chromium |
| LangChain, LangGraph, CrewAI, browser-use, your own loop | Browser actions are automatic if the tools use the recorded `page`; log thoughts yourself | Works through the Playwright hook |
| Other MCP clients (Cursor, Gemini CLI, VS Code, Cline, ...) | Point them at `agentrecordz mcp` | Should work, not tested |
| Selenium, computer-use style control, other Python code | Manually, with `log_action` / `log_thought` | Manual |
| Puppeteer or other non-Python tools | Only through the MCP server | Not supported otherwise |

**What is recorded:** only what the agent does through the AgentRecordz browser tools (or a Playwright `page` you gave it). The agent's file edits, terminal commands and its own built-in browser are not recorded.

Tested on Windows with Python 3.9, 3.11 and 3.14. Linux and macOS are expected to work and are checked by the project's CI.

---

## Install

You need **Node.js 18+** *or* **Python 3.9+** (3.10+ for coding agents). Pick one way.

### Option A: `npx` (no manual setup)

`npx` creates a private Python environment in `~/.agentrecordz/venv` the first time (it installs the library and Chromium for you), then runs the command.

```bash
npx agentrecordz doctor        # checks everything and tells you what is missing
```

> **Download first?** On the repository page press **Code → Download ZIP** (or `git clone` it) and open a terminal in that folder. From there `npx . doctor` does the same as `npx agentrecordz doctor`. Use `npx .` instead of `npx agentrecordz` in every example below if you installed from the download and the package is not on npm yet.

### Option B: Python (pip)

Open a terminal in the downloaded folder.

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install ".\packages\sdk-python[playwright,mcp]"
python -m playwright install chromium
python -m agentrecordz doctor
```

**macOS and Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "./packages/sdk-python[playwright,mcp]"
python -m playwright install chromium     # Linux: add --with-deps
python -m agentrecordz doctor
```

In the rest of this file, `agentrecordz <command>` means whichever you use: `npx agentrecordz <command>` or `python -m agentrecordz <command>`.

---

## Quick start: four steps

![Connect, ask your agent, it records, replay it](docs/images/quickstart.png)

```bash
# 1. Connect your agent (claude-code, codex or antigravity), run inside your project folder
agentrecordz setup claude-code

# 2. Restart the agent and ask it to use a browser
#    "Open example.com and tell me the page heading."

# 3. It records by itself and prints the id of the run, e.g. run_3f9a1c2b7d

# 4. Replay it (opens your browser)
agentrecordz view
```

Want **every** browser task recorded without asking? Add `--always`:

```bash
agentrecordz setup claude-code --always
```

---

## Cheat sheet

### The `npx` commands (copy and paste)

No install needed beyond Node.js 18+ and Python 3.10+. From a downloaded copy of the repository use `npx .` instead of `npx agentrecordz`.

```bash
npx agentrecordz doctor                    # check the install
npx agentrecordz setup claude-code         # connect Claude Code   (or: codex, antigravity)
npx agentrecordz setup claude-code --always  # ...and record every browser task
npx agentrecordz list                      # list saved recordings
npx agentrecordz view                      # replay the latest recording
npx agentrecordz view run_3f9a1c2b7d       # replay a specific one
npx agentrecordz export                    # save the latest as one .html file
npx agentrecordz export --format zip       # ...or as a .zip
npx agentrecordz info run_3f9a1c2b7d       # print the raw data
```

Same commands with Python: replace `npx agentrecordz` with `python -m agentrecordz`.

### Every task


| I want to... | Command |
|---|---|
| Connect an agent to AgentRecordz | `agentrecordz setup claude-code` (or `codex`, `antigravity`) |
| ...for all my folders, not just this one | `agentrecordz setup claude-code --user` |
| ...and make it record every browser task | `agentrecordz setup claude-code --always` |
| Preview what setup would change | `agentrecordz setup claude-code --dry-run` |
| **Start recording** (agents) | Just ask the agent to use a browser. Recording starts on the first browser step. You may also say "record this" |
| **Start recording** (Playwright) | `with agentrecordz.record(task_name="...", page=page):` |
| **Save** the recording | Automatic. Saved after every step to `~/.agentrecordz/runs/<id>/` (agents) or `./.agentrecordz/runs/<id>/` (Python) |
| Stop recording | Agent: ask it to "stop recording" (or just end the session). Python: leave the `with` block |
| List saved recordings | `agentrecordz list` |
| **View** the latest recording | `agentrecordz view` |
| View a specific recording | `agentrecordz view run_3f9a1c2b7d` |
| View a file someone sent you | `agentrecordz view recording.zip` |
| **Export** as one `.html` file (opens anywhere) | `agentrecordz export` (or `agentrecordz export <id> -o demo.html`) |
| Export as a `.zip` | `agentrecordz export <id> --format zip` |
| Print the raw data | `agentrecordz info <id>` |
| Check your install | `agentrecordz doctor` |
| Send a recording to someone | `agentrecordz export`, then send the file. See [Share a recording](#share-a-recording) |

---

## Claude Code

**1. Connect** (run in your project folder):

```bash
agentrecordz setup claude-code            # this project only
agentrecordz setup claude-code --user     # all projects
agentrecordz setup claude-code --always   # also: record every browser task
```

This writes `.mcp.json` (the browser tools), the `record-browser-session` skill in `.claude/skills/`, and with `--always` a short rule in `CLAUDE.md`. Existing files are merged and a `.bak` copy is kept. With `--user` it runs `claude mcp add --scope user` for you.

**2. Restart Claude Code** and approve the `agentrecordz` server when asked. Check with `/mcp`.

**3. Ask for browser work:**

> Open example.com, click the link, and tell me what the page says.

Claude uses `browser_navigate`, `browser_click`, `browser_type` and similar tools (listed [below](#what-the-agent-can-do-through-agentrecordz)). The first one starts the recording. When it finishes it calls `stop_recording`, which replies with the id and the command to view it.

**4. View it:**

```bash
agentrecordz view
```

Manual setup instead? Copy [deployment/claude-code/](deployment/claude-code/README.md) into your project.

---

## Codex

```bash
agentrecordz setup codex            # this project (.codex/config.toml, .agents/skills, AGENTS.md rule with --always)
agentrecordz setup codex --user     # all projects (~/.codex/AGENTS.md)
agentrecordz setup codex --always
```

Restart Codex (CLI, IDE extension or app), trust the project if asked, then ask for browser work as above. Replay with `agentrecordz view`.

Details and manual setup: [deployment/codex/](deployment/codex/README.md).

---

## Antigravity

```bash
agentrecordz setup antigravity            # .agents/mcp_config.json, .agents/skills, AGENTS.md rule with --always
agentrecordz setup antigravity --user     # ~/.gemini/config/...
agentrecordz setup antigravity --always
```

Restart Antigravity, open the MCP servers list to confirm `agentrecordz` is connected, then ask for browser work. Replay with `agentrecordz view`.

Details and manual setup: [deployment/antigravity/](deployment/antigravity/README.md).

### What the agent can do through AgentRecordz

`start_recording` (optional), `browser_navigate`, `browser_snapshot`, `browser_click`, `browser_type`, `browser_press`, `browser_select`, `browser_back`, `browser_screenshot`, `log_thought`, `log_tool_call`, `stop_recording`. Pages are read as an accessibility tree, so the agent can act without guessing coordinates.

By default only `http`, `https` and `about` addresses are allowed. Set `AGENTRECORDZ_ALLOW_FILE_URLS=1` to allow `file:` pages.

---

## Playwright (Python)

Install with Option B above (or `npx`), then:

```python
import agentrecordz
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()

    # START recording: everything inside this block is recorded
    with agentrecordz.record(task_name="Search Wikipedia", page=page) as session:
        session.log_thought("Opening Wikipedia")
        page.goto("https://www.wikipedia.org")

        session.log_thought("Searching")
        page.fill("input#searchInput", "Artificial Intelligence")
        page.get_by_role("button", name="Search").click()
    # SAVED here, to ./.agentrecordz/runs/<id>/

    browser.close()
```

Then view it:

```bash
agentrecordz view
```

**Async Playwright:** use `async with`:

```python
async with agentrecordz.record(task_name="Search", page=page) as session:
    await page.goto("https://example.com")
```

**Without a browser** (log reasoning and tool calls of any agent):

```python
with agentrecordz.record(task_name="Analyze report") as session:
    session.log_thought("Fetching the data first")
    session.log_tool_call("warehouse_api", arguments={"quarter": "Q3"}, result={"rows": 1428})
```

**Anything not captured automatically** (Selenium, mouse control, ...):

```python
session.log_action("click", screenshot=png_bytes, cursor_x=640, cursor_y=360)
```

| Option of `record()` | Meaning |
|---|---|
| `task_name` | Title of the recording |
| `page` | Playwright page to record |
| `tags` | Labels stored with the run |
| `output_dir` | Where to save (default `.agentrecordz/runs`) |
| `capture_input_text` | `False` stores no typed text at all |
| `share` | `True` uploads to your own player when the run ends |

Other session methods: `protect(locator)` and `scrub(text)` hide extra secrets, `checkpoint()` saves mid-run, `switch_page(page)` follows another tab.

Try the bundled demos:

```bash
python packages/sdk-python/examples/demo_playwright.py    # records a Wikipedia search
python packages/sdk-python/examples/demo_no_browser.py    # no browser needed
agentrecordz view
```

---

## Command reference

| Command | What it does |
|---|---|
| `agentrecordz setup <agent>` | Connect `claude-code`, `codex` or `antigravity`. Options: `--project <folder>`, `--user`, `--always`, `--dry-run` |
| `agentrecordz view [run]` | Replay at `http://localhost:8420`. `run` is an id, a folder or a `.zip`. Default: latest. Options: `--port`, `--runs-dir`, `--no-browser` |
| `agentrecordz list` | List saved runs |
| `agentrecordz info <run>` | Print a run's `trace.json` |
| `agentrecordz export [run]` | Write one `.html` (default) or `.zip`. Options: `--format html\|zip`, `-o <file>`, `--runs-dir` |
| `agentrecordz doctor` | Check Python, Playwright, Chromium, the MCP library and which agents are connected |
| `agentrecordz mcp` | Run the MCP server (agents start it themselves) |

The player has play/pause, 1×/1.5×/2× speed, arrow keys to step, click markers on the screenshot and a JSON download.

![The replay player](docs/images/replay.png)

---

## Where recordings are saved

```
run_3f9a1c2b7d/
  trace.json          every step, thought and tool call
  screenshots/        one image per step
```

| Who recorded | Folder |
|---|---|
| Python SDK | `./.agentrecordz/runs/` |
| Agents (MCP) | `~/.agentrecordz/runs/` |

Change it with `--runs-dir` or `AGENTRECORDZ_RUNS_DIR`. `list`, `view`, `export` look in `./.agentrecordz/runs` first, then `~/.agentrecordz/runs`.

| Setting (environment variable) | Meaning |
|---|---|
| `AGENTRECORDZ_RUNS_DIR` | Where runs are saved and read |
| `AGENTRECORDZ_HEADLESS` | `0` shows the browser window for MCP recordings |
| `AGENTRECORDZ_BROWSER_CHANNEL` | Use installed `chrome` or `msedge` instead of bundled Chromium |
| `AGENTRECORDZ_ALLOW_FILE_URLS` | `1` lets agents open `file:` pages |
| `AGENTRECORDZ_HOME` | Folder for the `npx` private environment (default `~/.agentrecordz`) |
| `AGENTRECORDZ_PYTHON` | Python for `npx` to use |

---

## Share a recording

Recordings never leave your computer by themselves. To show one to someone, send them a file:

- `agentrecordz export` makes one `.html` that opens in any browser, offline, with the screenshots inside.
- `agentrecordz export --format zip` creates a `.zip` archive of the run folder.

The other person opens the `.html` in any browser, or runs `agentrecordz view recording.zip`.

### Optional: the web player (local)

`agentrecordz view` already replays everything. If you prefer the Next.js player, run it on your own machine (Node.js 20+):

```bash
cd apps/web-player
npm ci
npm run dev          # http://localhost:3420/v/<run_id>
```

It reads recordings from `AGENTRECORDZ_RUNS_DIR`, `~/.agentrecordz/runs` or `./.agentrecordz/runs`. It is not meant to be hosted on the internet.

---

## Privacy

![Features](docs/images/features.png)

- Text typed into password, card number, CVV, one-time code, secret and token fields is stored as `[redacted]`.
- **Nothing else is redacted.** Screenshots show whatever was on screen. Web addresses, thoughts, tool inputs and outputs and error messages are stored as written. Use `session.protect(...)` / `session.scrub(...)` for more.
- **Anyone with a share link or an exported file can see everything in it.** Look through a run before you send it.
- Nothing leaves your computer unless you configure sharing.

---

## Troubleshooting

Start with `agentrecordz doctor`. It lists what is missing and which agents are connected.

| Problem | Fix |
|---|---|
| `agentrecordz` command not found or blocked | Use `python -m agentrecordz` or `npx agentrecordz` |
| `Executable doesn't exist` | `python -m playwright install chromium` |
| `npx` says no Python found | Install Python 3.10+, or set `AGENTRECORDZ_PYTHON` |
| PowerShell will not run `Activate.ps1` | `Set-ExecutionPolicy -Scope Process RemoteSigned` and retry |
| Port 8420 is in use | `agentrecordz view --port 8421` |
| The agent does not show the tools | Run `setup` again, **restart the agent**, approve the server |
| `No runs found` | The agent may have saved to `~/.agentrecordz/runs`; check `agentrecordz list` and `--runs-dir` |

---

## Limitations

- `page.mouse`, `page.keyboard` and ElementHandle actions are not captured automatically in the SDK.
- Direct SDK recording follows one tab (use `switch_page`). The MCP server follows new tabs.
- Screenshots add some time to each browser action.
- With the SDK, the trace is written when the `with` block ends, so a killed process loses it (call `checkpoint()` to save earlier). The MCP server saves after every step.
- Agents that do not use the AgentRecordz tools are not recorded. That is why `--always` exists, but an agent can still ignore a rule.
- Codex and Antigravity have been set up but not run end to end by the authors yet. Please report problems.

---

## Project layout

```
bin/                   The npx launcher
packages/sdk-python/   Python library, command line, offline player and MCP server
apps/web-player/       Web player and upload API for sharing
deployment/            Ready-made files for Claude Code, Codex and Antigravity
docs/images/           Pictures used in this file
ARCHITECTURE.md        Design and trace.json format
CONTRIBUTING.md        How to develop and test
RELEASING.md           How to publish new versions
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache 2.0. See [LICENSE](LICENSE).
