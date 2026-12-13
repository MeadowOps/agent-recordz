# Google Antigravity (app, IDE and CLI)

Do step 1 in [../README.md](../README.md) first, then restart the agent after setup.

## Automatic

```bash
agentrecordz setup antigravity            # this project
agentrecordz setup antigravity --user     # all projects
agentrecordz setup antigravity --always   # also record every browser task
```

(`agentrecordz` = `npx agentrecordz` or `python -m agentrecordz`.)

## Manual

1. Copy `.agents/mcp_config.json` into your project's `.agents/` folder, or merge
   the `agentrecordz` entry into `~/.gemini/config/mcp_config.json`.
2. Copy `.agents/skills/record-browser-session/` into your project's
   `.agents/skills/` (or into `~/.gemini/config/skills/`).
3. If `python` is not the interpreter with AgentRecordz, set `command` to its full path.

## Check

CLI: type `/mcp`. IDE: open the agent panel menu, then **MCP Servers**.
`agentrecordz` should show as connected. If it is missing after a project
install, use `--user` instead.

Antigravity has its own built-in browser. Ask it to use the `agentrecordz`
tools, otherwise nothing is recorded.
