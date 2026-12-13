"""
test_recorder.py — Unit tests for the AgentRecordz Python SDK.

Run with:
    pytest packages/sdk-python/tests/ -v
"""

from __future__ import annotations

import io
import json
import threading
from datetime import datetime, timezone

import httpx
import pytest

import agentrecordz
from agentrecordz.cli import _build_player_html, _make_server
from agentrecordz.console import say

# ---------------------------------------------------------------------------
# Schema tests
# ---------------------------------------------------------------------------

class TestSchema:
    def test_trace_run_creation(self):
        from agentrecordz.schema import AgentFramework, RunStatus, TraceRun
        run = TraceRun(
            run_id="run_test001",
            task_name="Test Task",
            framework=AgentFramework.playwright,
            status=RunStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        assert run.run_id == "run_test001"
        assert run.task_name == "Test Task"
        assert run.version == "1.0.0"
        assert run.steps == []

    def test_trace_run_serialization(self):
        from agentrecordz.schema import RunStatus, TraceRun
        run = TraceRun(
            run_id="run_serial",
            task_name="Serialization Test",
            status=RunStatus.success,
            started_at=datetime.now(timezone.utc),
        )
        json_str = run.to_json()
        data = json.loads(json_str)
        assert data["run_id"] == "run_serial"
        assert data["version"] == "1.0.0"
        assert data["steps"] == []

    def test_trace_run_roundtrip(self):
        from agentrecordz.schema import RunStatus, StepType, TraceRun, TraceStep
        run = TraceRun(
            run_id="run_roundtrip",
            task_name="Roundtrip Test",
            status=RunStatus.success,
            started_at=datetime.now(timezone.utc),
        )
        step = TraceStep(
            step_index=0,
            timestamp_ms=1500,
            type=StepType.thought,
            thought="Hello from the agent",
        )
        run.add_step(step)
        json_str = run.to_json()
        restored = TraceRun.from_json(json_str)
        assert restored.run_id == run.run_id
        assert len(restored.steps) == 1
        assert restored.steps[0].thought == "Hello from the agent"

    def test_add_step_auto_indexes(self):
        from agentrecordz.schema import RunStatus, StepType, TraceRun, TraceStep
        run = TraceRun(
            run_id="run_idx",
            task_name="Index Test",
            status=RunStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        for i in range(5):
            run.add_step(TraceStep(
                step_index=99,  # Should be overwritten
                timestamp_ms=i * 1000,
                type=StepType.thought,
                thought=f"Step {i}",
            ))
        for i, step in enumerate(run.steps):
            assert step.step_index == i

    def test_step_types(self):
        from agentrecordz.schema import StepType
        for t in ["navigation", "click", "fill", "press", "thought", "error", "tool_call"]:
            assert StepType(t) is not None

    def test_cursor_position(self):
        from agentrecordz.schema import CursorPosition
        cursor = CursorPosition(x=842, y=315)
        assert cursor.x == 842
        assert cursor.y == 315

    def test_visual_capture_defaults(self):
        from agentrecordz.schema import VisualCapture
        vc = VisualCapture()
        assert vc.viewport.width == 1280
        assert vc.viewport.height == 720
        assert vc.cursor is None
        assert vc.screenshot_file is None


# ---------------------------------------------------------------------------
# Recorder tests
# ---------------------------------------------------------------------------

class TestRecordSession:
    def test_record_creates_run(self, tmp_path):
        """RecordSession should create a TraceRun with correct metadata."""
        import agentrecordz
        with agentrecordz.record(
            task_name="Test Record",
            output_dir=str(tmp_path / "runs"),
        ) as session:
            assert session.run.task_name == "Test Record"
            assert session.run.run_id.startswith("run_")

    def test_log_thought_appends_step(self, tmp_path):
        """log_thought() should append a TraceStep with type=thought."""
        import agentrecordz
        from agentrecordz.schema import StepType
        with agentrecordz.record(
            task_name="Thought Test",
            output_dir=str(tmp_path / "runs"),
        ) as session:
            step = session.log_thought("Agent is thinking")
            assert step.type == StepType.thought
            assert step.thought == "Agent is thinking"
            assert len(session.run.steps) == 1

    def test_multiple_thoughts(self, tmp_path):
        """Multiple log_thought() calls should accumulate steps."""
        import agentrecordz
        with agentrecordz.record(
            task_name="Multi Thought",
            output_dir=str(tmp_path / "runs"),
        ) as session:
            for i in range(10):
                session.log_thought(f"Step {i}")
        assert len(session.run.steps) == 10

    def test_session_success_on_clean_exit(self, tmp_path):
        """Session should mark status=success on clean exit."""
        import agentrecordz
        from agentrecordz.schema import RunStatus
        with agentrecordz.record(
            task_name="Clean Exit",
            output_dir=str(tmp_path / "runs"),
        ) as session:
            session.log_thought("All good")
        assert session.run.status == RunStatus.success

    def test_session_records_error_on_exception(self, tmp_path):
        """Session should record error steps when an exception occurs."""
        import agentrecordz
        from agentrecordz.schema import RunStatus, StepType
        try:
            with agentrecordz.record(
                task_name="Error Case",
                output_dir=str(tmp_path / "runs"),
            ) as session:
                raise ValueError("Something went wrong")
        except ValueError:
            pass
        assert session.run.status == RunStatus.error
        error_steps = [s for s in session.run.steps if s.type == StepType.error]
        assert len(error_steps) == 1
        assert "Something went wrong" in (error_steps[0].thought or "")

    def test_duration_recorded(self, tmp_path):
        """Session should record non-zero duration_ms on exit."""
        import agentrecordz
        with agentrecordz.record(
            task_name="Duration Test",
            output_dir=str(tmp_path / "runs"),
        ) as session:
            session.log_thought("Quick step")
        assert session.run.duration_ms is not None
        assert session.run.duration_ms >= 0

    def test_trace_json_written_to_disk(self, tmp_path):
        """Exporter should write trace.json to disk on session exit."""
        import agentrecordz
        with agentrecordz.record(
            task_name="Disk Write",
            output_dir=str(tmp_path / "runs"),
        ) as session:
            session.log_thought("Writing to disk")

        run_id = session.run_id
        trace_path = tmp_path / "runs" / run_id / "trace.json"
        assert trace_path.exists(), "trace.json should exist after session exit"
        data = json.loads(trace_path.read_text())
        assert data["run_id"] == run_id
        assert data["task_name"] == "Disk Write"


# ---------------------------------------------------------------------------
# Exporter tests
# ---------------------------------------------------------------------------

class TestLocalExporter:
    def test_save_screenshot_webp(self, tmp_path):
        """Should convert a PNG to WebP when Pillow is available."""
        from agentrecordz.exporter import LocalExporter
        from agentrecordz.schema import RunStatus, TraceRun

        run = TraceRun(
            run_id="run_webp",
            task_name="WebP Test",
            status=RunStatus.running,
            started_at=datetime.now(timezone.utc),
        )
        exporter = LocalExporter(run, output_dir=str(tmp_path / "runs"))
        exporter.setup()

        # Create a 1x1 white PNG in memory
        import io
        try:
            from PIL import Image
            buf = io.BytesIO()
            Image.new("RGB", (10, 10), color=(255, 255, 255)).save(buf, format="PNG")
            png_bytes = buf.getvalue()
        except ImportError:
            pytest.skip("Pillow not installed")

        relative_path = exporter.save_screenshot(png_bytes, step_index=0)
        assert relative_path.endswith(".webp")
        saved = tmp_path / "runs" / "run_webp" / relative_path
        assert saved.exists()

    def test_finalize_writes_trace_json(self, tmp_path):
        """finalize() should write trace.json containing the run data."""
        from agentrecordz.exporter import LocalExporter
        from agentrecordz.schema import RunStatus, StepType, TraceRun, TraceStep

        run = TraceRun(
            run_id="run_finalize",
            task_name="Finalize Test",
            status=RunStatus.success,
            started_at=datetime.now(timezone.utc),
        )
        run.add_step(TraceStep(
            step_index=0, timestamp_ms=100,
            type=StepType.thought, thought="Done",
        ))

        exporter = LocalExporter(run, output_dir=str(tmp_path / "runs"))
        exporter.setup()
        exporter.finalize()

        trace_path = tmp_path / "runs" / "run_finalize" / "trace.json"
        assert trace_path.exists()
        data = json.loads(trace_path.read_text())
        assert data["run_id"] == "run_finalize"
        assert len(data["steps"]) == 1


# ---------------------------------------------------------------------------
# CLI tests
# ---------------------------------------------------------------------------

class TestCLI:
    def test_cli_list_empty(self, tmp_path):
        """agentrecordz list on empty dir should not crash."""
        from click.testing import CliRunner

        from agentrecordz.cli import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--runs-dir", str(tmp_path)])
        assert result.exit_code == 0

    def test_cli_info_missing_run(self, tmp_path):
        """agentrecordz info on missing run_id should exit with code 1."""
        from click.testing import CliRunner

        from agentrecordz.cli import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["info", "run_nonexistent", "--runs-dir", str(tmp_path)])
        assert result.exit_code == 1

    def test_cli_view_missing_run(self, tmp_path):
        """agentrecordz view on missing run_id should exit with code 1."""
        from click.testing import CliRunner

        from agentrecordz.cli import cli

        runner = CliRunner()
        result = runner.invoke(cli, ["view", "run_ghost", "--runs-dir", str(tmp_path)])
        assert result.exit_code == 1


# ---------------------------------------------------------------------------
# Tool calls, local server and sharing
# ---------------------------------------------------------------------------

def test_log_tool_call_accepts_unserialisable_values(tmp_path):
    with agentrecordz.record("Tools", output_dir=str(tmp_path)) as session:
        session.log_tool_call("search", arguments={"when": datetime.now(timezone.utc)},
                              result=object())

    data = json.loads((tmp_path / session.run_id / "trace.json").read_text(encoding="utf-8"))
    assert data["steps"][0]["tool_call"]["tool_name"] == "search"


def test_printing_survives_a_cp1252_console():
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    say("✅ saved → here", file=stream)
    stream.flush()
    assert b"saved" in stream.buffer.getvalue()


def test_local_server_serves_player_and_files_without_writing(tmp_path):
    with agentrecordz.record("<!--<script>", output_dir=str(tmp_path)) as session:
        session.log_thought("</script>")
    run_dir = tmp_path / session.run_id
    html = _build_player_html(session.run_id, run_dir / "trace.json")
    assert "<!--<script>" not in html

    server = _make_server(run_dir, html, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        assert "AgentRecordz" in httpx.get(base + "/", trust_env=False).text
        assert httpx.get(base + "/trace.json", trust_env=False).json()["run_id"] == session.run_id
    finally:
        server.shutdown()
        server.server_close()
    assert sorted(p.name for p in run_dir.iterdir()) == ["screenshots", "trace.json"]


def test_local_server_ignores_dropped_connections(tmp_path, capsys):
    server = _make_server(tmp_path, "<html></html>", 0)
    try:
        try:
            raise ConnectionAbortedError
        except ConnectionAbortedError:
            server.handle_error(None, ("127.0.0.1", 1))
    finally:
        server.server_close()
    assert capsys.readouterr().err == ""


# ---------------------------------------------------------------------------
# export / view of files
# ---------------------------------------------------------------------------

def _record_with_screenshot(tmp_path):
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, format="PNG")
    with agentrecordz.record("Export me", output_dir=str(tmp_path)) as session:
        session.log_thought("hello")
        session.log_action("click", screenshot=buffer.getvalue(), cursor_x=5, cursor_y=5)
    return session


def test_export_html_is_one_self_contained_file(tmp_path, monkeypatch):
    from click.testing import CliRunner

    from agentrecordz.cli import cli

    session = _record_with_screenshot(tmp_path / "runs")
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(cli, ["export", session.run_id, "--runs-dir", str(tmp_path / "runs")])

    assert result.exit_code == 0, result.output
    page = (tmp_path / f"{session.run_id}.html").read_text(encoding="utf-8")
    assert "data:image/webp;base64," in page and "Export me" in page
    assert 'href="trace.json"' not in page


def test_export_zip_can_be_viewed_and_rejects_unexpected_files(tmp_path, monkeypatch):
    import zipfile

    from click.testing import CliRunner

    from agentrecordz.cli import _extract_bundle, cli

    session = _record_with_screenshot(tmp_path / "runs")
    monkeypatch.chdir(tmp_path)
    CliRunner().invoke(cli, ["export", "--format", "zip", "--runs-dir", str(tmp_path / "runs")])
    archive = tmp_path / f"{session.run_id}.zip"
    assert archive.is_file()

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(evil, "w") as target:
        for name in source.namelist():
            target.writestr(name, source.read(name))
        target.writestr("../escape.txt", "x")
        target.writestr("notes.txt", "x")
    unpacked = _extract_bundle(evil, tmp_path / "scratch")

    assert sorted(p.name for p in unpacked.iterdir()) == ["screenshots", "trace.json"]
    assert not (tmp_path / "escape.txt").exists()
