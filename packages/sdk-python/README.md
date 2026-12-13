# AgentRecordz Python SDK

Record AI agent runs (Playwright actions, screenshots, reasoning, tool calls) and replay them offline.

```bash
pip install "./packages/sdk-python[playwright]"   # from the repository root
playwright install chromium
```

```python
with agentrecordz.record(task_name="My task", page=page) as session:
    session.log_thought("Opening the site")
    page.goto("https://example.com")
```

```bash
agentrecordz view     # replay the latest run
```

For Claude Code, Codex and Antigravity, install the `mcp` extra, then run `agentrecordz setup claude-code` (or `codex`, `antigravity`; add `--always` to record every browser task). Other commands: `view`, `list`, `info`, `export`, `doctor`, `mcp`.

Full documentation, privacy notes and sharing (export to one file) are in the repository's main README.
