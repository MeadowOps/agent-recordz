# OpenAI Codex (CLI, IDE extension and app)

Do step 1 in [../README.md](../README.md) first, then restart the agent after setup.

## Automatic

```bash
agentrecordz setup codex            # this project
agentrecordz setup codex --user     # all projects
agentrecordz setup codex --always   # also record every browser task
```

(`agentrecordz` = `npx agentrecordz` or `python -m agentrecordz`.)

## Manual

1. Add the contents of `.codex/config.toml` to `~/.codex/config.toml`, or to
   `.codex/config.toml` in your project. Codex reads a project's config only
   after you mark the project as trusted.
2. Copy `.agents/skills/record-browser-session/` into your project (or into
   `~/.agents/skills/`).
3. If `python` is not the interpreter with AgentRecordz, set `command` to its full path.

Or register the server with one command:

```bash
codex mcp add agentrecordz -- python -m agentrecordz.mcp_server
```

## Check

Run `codex mcp list`: `agentrecordz` should be listed. Then ask Codex to record
a browser session.
