"""
setup_agents.py — Connect AgentRecordz to Claude Code, Codex and Antigravity.

    agentrecordz setup claude-code                  this folder
    agentrecordz setup codex --user                 every folder
    agentrecordz setup antigravity --always         also tell the agent to record by default

Existing settings are kept, and a .bak copy is made before a file is changed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

from agentrecordz.console import say

AGENTS = ("claude-code", "codex", "antigravity")
NAME = "agentrecordz"
SKILL = "record-browser-session"
SERVER_ARGS = ["-m", "agentrecordz.mcp_server"]
ASSETS = Path(__file__).parent / "assets"
RULE_START = "<!-- agentrecordz:start -->"
RULE_END = "<!-- agentrecordz:end -->"

# Where each agent looks for its files, relative to a project or to your home folder.
LAYOUT = {
    "claude-code": {"skills": ".claude/skills", "rules": {"project": "CLAUDE.md", "user": ".claude/CLAUDE.md"}},
    "codex": {"skills": ".agents/skills", "rules": {"project": "AGENTS.md", "user": ".codex/AGENTS.md"}},
    "antigravity": {
        "skills": {"project": ".agents/skills", "user": ".gemini/config/skills"},
        "rules": {"project": "AGENTS.md", "user": ".gemini/config/AGENTS.md"},
    },
}


class SetupError(Exception):
    """Something the user can fix; the message says how."""


class Installer:
    def __init__(self, project: Optional[Path], dry_run: bool = False) -> None:
        self.project = project
        self.dry_run = dry_run
        self.scope = "project" if project else "user"
        self.base = project or Path.home()

    # -- helpers ---------------------------------------------------------

    def env(self) -> Dict[str, str]:
        """Project setups keep recordings inside the project."""
        if self.project is None:
            return {}
        return {"AGENTRECORDZ_RUNS_DIR": str(self.project / ".agentrecordz" / "runs")}

    def write(self, path: Path, content: str) -> None:
        say(f"{'would write' if self.dry_run else 'wrote'}: {path}")
        if self.dry_run:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_text(encoding="utf-8") != content:
            shutil.copy2(path, path.with_name(path.name + ".bak"))
        path.write_text(content, encoding="utf-8")

    def where(self, layout_value: object) -> str:
        return layout_value[self.scope] if isinstance(layout_value, dict) else str(layout_value)

    def skill(self, agent: str) -> None:
        folder = self.base / self.where(LAYOUT[agent]["skills"]) / SKILL
        self.write(folder / "SKILL.md", (ASSETS / "SKILL.md").read_text(encoding="utf-8"))

    def rule(self, agent: str) -> None:
        """Add (or refresh) the always-record instructions in the agent's rules file."""
        path = self.base / self.where(LAYOUT[agent]["rules"])
        block = f"{RULE_START}\n{(ASSETS / 'RULE.md').read_text(encoding='utf-8').strip()}\n{RULE_END}\n"
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        if RULE_START in existing and RULE_END in existing:
            head, rest = existing.split(RULE_START, 1)
            content = head + block + rest.split(RULE_END, 1)[1].lstrip("\n")
        else:
            content = f"{existing.rstrip()}\n\n{block}" if existing.strip() else block
        self.write(path, content)

    def merge_json(self, path: Path) -> None:
        text = path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""
        try:
            config = json.loads(text) if text else {}
        except json.JSONDecodeError as exc:
            raise SetupError(f"{path} is not valid JSON ({exc}). Nothing was changed.") from exc
        entry: Dict[str, object] = {"command": sys.executable, "args": SERVER_ARGS}
        if self.env():
            entry["env"] = self.env()
        config.setdefault("mcpServers", {})[NAME] = entry
        self.write(path, json.dumps(config, indent=2) + "\n")

    # -- agents ----------------------------------------------------------

    def claude_code(self) -> None:
        if self.project is not None:
            self.merge_json(self.project / ".mcp.json")
        else:  # User-wide settings are managed by Claude Code itself.
            command = ["mcp", "add", "--scope", "user", NAME, "--", sys.executable, *SERVER_ARGS]
            claude = shutil.which("claude")
            if self.dry_run or claude is None:
                say("run this yourself: claude " + subprocess.list2cmdline(command))
            elif subprocess.run([claude, *command]).returncode != 0:
                raise SetupError(
                    "Claude Code did not add the server (see its message above). If it is already "
                    f"registered, run `claude mcp remove --scope user {NAME}` and try again."
                )

    def codex(self) -> None:
        path = self.base / ".codex" / "config.toml"
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        if f"[mcp_servers.{NAME}]" in existing:
            say(f"unchanged: {path} already has [mcp_servers.{NAME}] (edit it by hand)")
            return
        block = (
            f"[mcp_servers.{NAME}]\n"
            f"command = {json.dumps(sys.executable)}\n"
            f"args = {json.dumps(SERVER_ARGS)}\n"
            "startup_timeout_sec = 30\n"
            "tool_timeout_sec = 120\n"
        )
        if self.env():
            block += f"\n[mcp_servers.{NAME}.env]\n"
            block += "".join(f"{k} = {json.dumps(v)}\n" for k, v in self.env().items())
        self.write(path, f"{existing.rstrip()}\n\n{block}" if existing.strip() else block)

    def antigravity(self) -> None:
        if self.project is not None:
            self.merge_json(self.project / ".agents" / "mcp_config.json")
        else:
            self.merge_json(Path.home() / ".gemini" / "config" / "mcp_config.json")

    def run(self, agent: str, always: bool = False) -> None:
        getattr(self, agent.replace("-", "_"))()
        self.skill(agent)
        if always:
            self.rule(agent)


def check_ready() -> None:
    """The MCP server needs Python 3.10+ and the `mcp` extra in this interpreter."""
    import importlib.util

    if sys.version_info < (3, 10):
        raise SetupError("Coding agents need Python 3.10 or newer; this is " + sys.version.split()[0])
    missing = [m for m in ("mcp", "playwright") if not importlib.util.find_spec(m)]
    if missing:
        raise SetupError(
            f"{sys.executable} is missing: {', '.join(missing)}.\n"
            'Install them:  python -m pip install "./packages/sdk-python[mcp]"\n'
            "and run:       python -m playwright install chromium"
        )
