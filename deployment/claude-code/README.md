# Claude Code

Do step 1 in [../README.md](../README.md) first, then restart the agent after setup.

## Automatic

```bash
agentrecordz setup claude-code            # this project
agentrecordz setup claude-code --user     # all projects
agentrecordz setup claude-code --always   # also record every browser task
```

(`agentrecordz` = `npx agentrecordz` or `python -m agentrecordz`.)

## Manual

1. Copy `.mcp.json` into your project root (or merge the `agentrecordz` entry
   into an existing one).
2. Copy `.claude/skills/record-browser-session/` into your project.
3. If `python` is not the interpreter with AgentRecordz, set `command` to its full path.

Or register the server with one command:

```bash
claude mcp add agentrecordz -- python -m agentrecordz.mcp_server
```

## Check

Start `claude` in the project, approve the project server when asked, and run
`/mcp`: `agentrecordz` should show as connected. Then ask Claude to record a
browser session.
