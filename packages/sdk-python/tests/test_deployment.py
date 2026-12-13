"""Tests for `agentrecordz setup` and the files in the deployment/ folder."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

from agentrecordz.cli import cli
from agentrecordz.setup_agents import ASSETS, RULE_END, RULE_START, Installer, SetupError

DEPLOYMENT = Path(__file__).resolve().parents[3] / "deployment"


@pytest.mark.skipif(not DEPLOYMENT.is_dir(), reason="not a repository checkout")
def test_skill_is_identical_everywhere():
    shipped = (ASSETS / "SKILL.md").read_text(encoding="utf-8")
    copies = list(DEPLOYMENT.rglob("SKILL.md"))
    assert len(copies) == 3
    assert all(p.read_text(encoding="utf-8") == shipped for p in copies)


@pytest.mark.parametrize(
    "agent, config, skills",
    [
        ("claude-code", ".mcp.json", ".claude/skills"),
        ("antigravity", ".agents/mcp_config.json", ".agents/skills"),
    ],
)
def test_json_setup_keeps_existing_servers(tmp_path, agent, config, skills):
    path = tmp_path / config
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"mcpServers": {"other": {"command": "x"}}}', encoding="utf-8")

    Installer(tmp_path).run(agent)

    servers = json.loads(path.read_text(encoding="utf-8"))["mcpServers"]
    assert servers["other"] == {"command": "x"}
    assert servers["agentrecordz"]["command"] == sys.executable
    assert path.with_name(path.name + ".bak").exists()
    assert (tmp_path / skills / "record-browser-session" / "SKILL.md").is_file()


def test_codex_setup_appends_once(tmp_path):
    path = tmp_path / ".codex" / "config.toml"
    path.parent.mkdir()
    path.write_text('model = "x"\n', encoding="utf-8")

    Installer(tmp_path).run("codex")
    first = path.read_text(encoding="utf-8")
    Installer(tmp_path).run("codex")

    assert path.read_text(encoding="utf-8") == first
    assert first.startswith('model = "x"')
    if sys.version_info >= (3, 11):
        import tomllib

        assert tomllib.loads(first)["mcp_servers"]["agentrecordz"]["command"] == sys.executable


@pytest.mark.parametrize("agent, rules", [("claude-code", "CLAUDE.md"), ("codex", "AGENTS.md"),
                                          ("antigravity", "AGENTS.md")])
def test_always_adds_rules_once_and_keeps_yours(tmp_path, agent, rules):
    (tmp_path / rules).write_text("# My own notes\n", encoding="utf-8")

    for _ in range(2):
        Installer(tmp_path).run(agent, always=True)

    text = (tmp_path / rules).read_text(encoding="utf-8")
    assert text.startswith("# My own notes")
    assert text.count(RULE_START) == text.count(RULE_END) == 1
    assert "browser_navigate" in text


def test_invalid_json_is_left_alone(tmp_path):
    path = tmp_path / ".mcp.json"
    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(SetupError):
        Installer(tmp_path).run("claude-code")
    assert path.read_text(encoding="utf-8") == "{ not json"


def test_dry_run_writes_nothing(tmp_path):
    for agent in ("claude-code", "codex", "antigravity"):
        Installer(tmp_path, dry_run=True).run(agent, always=True)
    assert list(tmp_path.iterdir()) == []


def test_setup_command(tmp_path):
    pytest.importorskip("mcp")
    result = CliRunner().invoke(cli, ["setup", "claude-code", "--project", str(tmp_path), "--always"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / ".mcp.json").is_file() and (tmp_path / "CLAUDE.md").is_file()

    both = CliRunner().invoke(cli, ["setup", "codex", "--project", str(tmp_path), "--user"])
    assert both.exit_code != 0


def test_doctor_reports_connected_agents(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / ".mcp.json").write_text('{"mcpServers": {"agentrecordz": {}}}', encoding="utf-8")

    output = CliRunner().invoke(cli, ["doctor"]).output

    assert "Claude Code: connected" in output
    assert "Codex: not set up here" in output
