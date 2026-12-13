"""
End-to-end test: a real MCP client talks to the server over stdio, which drives
a real headless Chromium. Skipped without the `mcp` extra or a browser.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

mcp = pytest.importorskip("mcp")
pytest.importorskip("playwright")

PAGE = b"""<title>Test</title>
<input aria-label="Name"><input type="password" aria-label="Password">
<button>Go</button><a href="/second" target="_blank">Open tab</a>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(PAGE if self.path == "/" else b"<title>Second</title><h1>Two</h1>")


@pytest.fixture(scope="module")
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()


def text_of(result):
    return "".join(getattr(block, "text", "") for block in result.content)


def ref(snapshot, label):
    return re.search(re.escape(label) + r"[^\n]*?\[ref=(\w+)\]", snapshot).group(1)


async def drive(site, runs, stop, explicit):
    params = mcp.StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentrecordz.mcp_server"],
        env={**os.environ, "AGENTRECORDZ_RUNS_DIR": str(runs)},
    )
    async with mcp.stdio_client(params) as streams:
        async with mcp.ClientSession(*streams) as client:
            await client.initialize()

            async def call(name, **arguments):
                return await client.call_tool(name, arguments)

            if explicit:
                started = await call("start_recording", task_name="MCP test")
                if started.is_error:
                    pytest.skip(text_of(started))
            assert (await call("browser_navigate", url="file:///etc/hosts")).is_error

            await call("browser_navigate", url=site, reason="Opening the form")
            page = text_of(await call("browser_snapshot"))
            await call("browser_type", target=ref(page, 'textbox "Name"'), text="ada")
            await call(
                "browser_type",
                target=ref(page, 'textbox "Password"'),
                text="hunter2-secret",
                reason="Typing hunter2-secret",
            )
            await call("browser_click", target=ref(page, 'button "Go"'))
            opened = await call("browser_click", target=ref(page, 'link "Open tab"'))
            assert "new tab" in text_of(opened)
            assert "Two" in text_of(await call("browser_snapshot"))
            await call("log_tool_call", tool_name="shell", arguments="ls", result="a.txt")
            if stop:
                assert "agentrecordz view" in text_of(await call("stop_recording"))


@pytest.mark.parametrize(
    "stop, explicit",
    [(True, True), (False, False)],
    ids=["named-and-stopped", "automatic-client-disconnects"],
)
def test_agent_session_is_recorded(site, tmp_path, stop, explicit):
    asyncio.run(drive(site, tmp_path, stop, explicit))

    (run_dir,) = tmp_path.iterdir()
    raw = (run_dir / "trace.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    assert "hunter2" not in raw
    types = [s["type"] for s in data["steps"]]
    assert types[:3] == ["thought", "navigation", "fill"]
    assert "tool_call" in types
    selectors = [s["action"]["selector"] for s in data["steps"] if s["action"]]
    assert 'button "Go"' in selectors
    if stop:
        assert data["status"] == "success"
    if not explicit:
        assert data["task_name"].startswith("Browse 127.0.0.1")
