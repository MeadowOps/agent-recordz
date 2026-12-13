"""
cli.py — Command-line interface for AgentRecordz.

Commands:
    agentrecordz setup <agent>   Connect Claude Code, Codex or Antigravity.
    agentrecordz view [run]      Replay a run (id, folder, .zip) in your browser.
    agentrecordz export [run]    Save a run as one .html file (or .zip) to share.
    agentrecordz list            List all locally saved runs.
    agentrecordz info <run_id>   Print run metadata as JSON.
    agentrecordz doctor          Check that everything is installed and connected.
    agentrecordz mcp             Run the MCP server.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import sys
import tempfile
import threading
import webbrowser
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import List, Optional

import click

from agentrecordz.console import say
from agentrecordz.schema import TraceRun

DEFAULT_OUTPUT_DIR = ".agentrecordz/runs"


def default_runs_dir() -> str:
    """AGENTRECORDZ_RUNS_DIR, else this folder's runs, else those in your home folder."""
    configured = os.environ.get("AGENTRECORDZ_RUNS_DIR")
    if configured:
        return configured
    home = Path.home() / ".agentrecordz" / "runs"
    if not Path(DEFAULT_OUTPUT_DIR).is_dir() and home.is_dir():
        return str(home)
    return DEFAULT_OUTPUT_DIR


DEFAULT_PORT = 8420
BUNDLE_FILE = re.compile(r"^(trace\.json|screenshots/step_\d{3,6}\.(webp|png))$")


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------

@click.group()
@click.version_option(package_name="agentrecordz")
def cli():
    """AgentRecordz — Loom for AI Agents 🎬

    Record, replay, and share AI agent browser sessions.
    """


# ---------------------------------------------------------------------------
# `agentrecordz view <run_id>`
# ---------------------------------------------------------------------------

@cli.command("view")
@click.argument("run", required=False)
@click.option(
    "--port", "-p",
    default=DEFAULT_PORT,
    show_default=True,
    help="Local HTTP port to serve the player on.",
)
@click.option(
    "--runs-dir", "-d",
    default=default_runs_dir,
    show_default=True,
    help="Base directory containing run folders.",
)
@click.option(
    "--no-browser",
    is_flag=True,
    default=False,
    help="Start server but do not open a browser tab.",
)
def view(run: Optional[str], port: int, runs_dir: str, no_browser: bool):
    """
    Replay a recording in the dual-pane player.

    RUN is a run id, a run folder, or a .zip made by `agentrecordz export`.

    \b
    Example:
        agentrecordz view                      # the most recent run
        agentrecordz view run_3f9a1c2b7d --port 9000
        agentrecordz view run_3f9a1c2b7d.zip
    """
    with tempfile.TemporaryDirectory(prefix="agentrecordz-") as scratch:
        run_dir = _find_run(run, runs_dir, Path(scratch))
        run_id = run_dir.name if run_dir.parent != Path(scratch) else (Path(run).stem if run else "run")
        player_html = _build_player_html(run_id, run_dir / "trace.json")
        _start_local_server(run_dir, player_html, port, run_id, no_browser)


def _find_run(run: Optional[str], runs_dir: str, scratch: Path) -> Path:
    """Return the folder holding a run's trace.json, or exit with a helpful message."""
    if run is None:
        runs = _saved_runs(Path(runs_dir))
        if not runs:
            click.echo(f"No runs found in {runs_dir}. Record something first.", err=True)
            sys.exit(1)
        return runs[0]

    given = Path(run)
    if given.suffix == ".zip" and given.is_file():
        return _extract_bundle(given, scratch)
    for candidate in (given, Path(runs_dir) / run):
        if (candidate / "trace.json").is_file():
            return candidate
        if candidate.is_dir():
            click.echo(f"Error: trace.json not found in {candidate}. The recording may be incomplete.", err=True)
            sys.exit(1)
    click.echo(
        f"Error: run '{run}' not found in {runs_dir}.\n   Run `agentrecordz list` to see available runs.",
        err=True,
    )
    sys.exit(1)


def _extract_bundle(archive: Path, scratch: Path) -> Path:
    """Unpack an exported .zip, keeping only the files a bundle may contain."""
    target = scratch / archive.stem
    try:
        with zipfile.ZipFile(archive) as bundle:
            for name in bundle.namelist():
                if BUNDLE_FILE.match(name):
                    destination = target / name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(bundle.read(name))
    except zipfile.BadZipFile:
        click.echo(f"Error: {archive} is not a valid zip file.", err=True)
        sys.exit(1)
    if not (target / "trace.json").is_file():
        click.echo(f"Error: {archive} does not contain a recording (trace.json).", err=True)
        sys.exit(1)
    return target


def _embed_screenshots(trace_json: str, run_dir: Path) -> str:
    """Replace screenshot file names with inline images, so one .html file is enough."""
    trace = json.loads(trace_json)
    for step in trace.get("steps", []):
        visual = step.get("visual") or {}
        name = visual.get("screenshot_file")
        if name and BUNDLE_FILE.match(name) and (run_dir / name).is_file():
            kind = "webp" if name.endswith(".webp") else "png"
            data = base64.b64encode((run_dir / name).read_bytes()).decode("ascii")
            visual["screenshot_file"] = f"data:image/{kind};base64,{data}"
    return json.dumps(trace)


def _build_player_html(run_id: str, trace_path: Path, embed: bool = False) -> str:
    """Generate a self-contained HTML player page (embed=True: screenshots included)."""
    trace_json = trace_path.read_text(encoding="utf-8")
    if embed:
        trace_json = _embed_screenshots(trace_json, trace_path.parent)
    download_button = "" if embed else (
        '<a id="download-btn" class="btn btn-primary" href="trace.json" download="trace.json">'
        "\u2b07 Download Raw Trace (JSON)</a>"
    )
    # The logo is inlined so exported files work offline.
    assets = Path(__file__).with_name("assets")
    logo = (assets / "logo-dark.svg").read_text(encoding="utf-8")
    favicon = base64.b64encode((assets / "logo-icon.svg").read_bytes()).decode("ascii")
    # Escape for safe embedding in a <script> tag
    safe_json = trace_json.replace("<", "\\u003c")
    run_id = html.escape(run_id)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>AgentRecordz Replay — {run_id}</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,{favicon}" />
<style>
  :root {{
    --bg: #0f0f13;
    --surface: #1a1a24;
    --border: #2a2a3a;
    --accent: #7c6df0;
    --accent-dim: #4a3fa0;
    --text: #e8e8f0;
    --text-muted: #888898;
    --success: #4ade80;
    --warning: #facc15;
    --error: #f87171;
    --cursor-ring: rgba(124, 109, 240, 0.7);
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace;
    background: var(--bg);
    color: var(--text);
    height: 100vh;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }}

  /* ── Header ── */
  header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 20px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    gap: 12px;
    flex-shrink: 0;
  }}
  .logo {{ display: flex; flex-shrink: 0; }}
  .logo svg {{ height: 26px; width: auto; }}
  .run-meta {{ font-size: 12px; color: var(--text-muted); flex: 1; padding-left: 16px; }}
  .run-meta strong {{ color: var(--text); }}
  .btn {{
    display: inline-flex; align-items: center; gap: 6px;
    padding: 6px 14px; border-radius: 6px; font-size: 12px; font-weight: 600;
    cursor: pointer; border: 1px solid var(--border); background: var(--surface);
    color: var(--text); text-decoration: none; transition: all 0.15s;
  }}
  .btn:hover {{ background: var(--border); border-color: var(--accent); }}
  .btn-primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .btn-primary:hover {{ background: var(--accent-dim); }}

  /* ── Main layout ── */
  main {{
    display: flex;
    flex: 1;
    overflow: hidden;
    gap: 1px;
    background: var(--border);
  }}

  /* ── Left pane — visual player ── */
  .left-pane {{
    flex: 1.4;
    display: flex;
    flex-direction: column;
    background: var(--bg);
    overflow: hidden;
  }}
  .screenshot-area {{
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    overflow: hidden;
    background: #080810;
  }}
  .screenshot-area img {{
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    display: block;
    border-radius: 4px;
  }}
  .no-screenshot {{
    color: var(--text-muted);
    font-size: 14px;
    text-align: center;
  }}
  /* Cursor pulse ring */
  .cursor-ring {{
    position: absolute;
    width: 32px;
    height: 32px;
    border-radius: 50%;
    border: 3px solid var(--accent);
    background: rgba(124, 109, 240, 0.25);
    transform: translate(-50%, -50%);
    pointer-events: none;
    animation: pulse 1.2s ease-out infinite;
  }}
  @keyframes pulse {{
    0%   {{ transform: translate(-50%, -50%) scale(1);   opacity: 1; }}
    70%  {{ transform: translate(-50%, -50%) scale(1.8); opacity: 0.3; }}
    100% {{ transform: translate(-50%, -50%) scale(2.2); opacity: 0; }}
  }}

  /* ── Playback controls ── */
  .controls {{
    padding: 12px 16px;
    background: var(--surface);
    border-top: 1px solid var(--border);
    flex-shrink: 0;
  }}
  .scrubber-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 10px;
  }}
  .time-label {{ font-size: 11px; color: var(--text-muted); min-width: 50px; }}
  .scrubber {{
    flex: 1;
    -webkit-appearance: none;
    height: 4px;
    border-radius: 2px;
    background: var(--border);
    outline: none;
    cursor: pointer;
  }}
  .scrubber::-webkit-slider-thumb {{
    -webkit-appearance: none;
    width: 14px; height: 14px;
    border-radius: 50%;
    background: var(--accent);
    cursor: pointer;
    box-shadow: 0 0 0 3px rgba(124,109,240,0.3);
  }}
  .btn-row {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .play-btn {{
    width: 36px; height: 36px;
    border-radius: 50%;
    background: var(--accent);
    border: none;
    color: white;
    font-size: 14px;
    cursor: pointer;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
    transition: background 0.15s;
  }}
  .play-btn:hover {{ background: var(--accent-dim); }}
  .speed-btn {{
    padding: 4px 10px;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: transparent;
    color: var(--text-muted);
    font-size: 11px; font-weight: 600;
    cursor: pointer;
    transition: all 0.15s;
  }}
  .speed-btn.active {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .step-counter {{
    margin-left: auto;
    font-size: 11px;
    color: var(--text-muted);
  }}

  /* ── Right pane — thought timeline ── */
  .right-pane {{
    width: 340px;
    min-width: 240px;
    display: flex;
    flex-direction: column;
    background: var(--bg);
    overflow: hidden;
  }}
  .pane-header {{
    padding: 12px 16px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--text-muted);
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }}
  .steps-list {{
    flex: 1;
    overflow-y: auto;
    padding: 8px 0;
  }}
  .steps-list::-webkit-scrollbar {{ width: 4px; }}
  .steps-list::-webkit-scrollbar-track {{ background: transparent; }}
  .steps-list::-webkit-scrollbar-thumb {{ background: var(--border); border-radius: 2px; }}

  .step-item {{
    padding: 10px 16px;
    cursor: pointer;
    border-left: 3px solid transparent;
    transition: all 0.12s;
    display: flex;
    gap: 10px;
    align-items: flex-start;
  }}
  .step-item:hover {{ background: rgba(124, 109, 240, 0.08); }}
  .step-item.active {{
    background: rgba(124, 109, 240, 0.14);
    border-left-color: var(--accent);
  }}
  .step-icon {{
    width: 22px; height: 22px;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 11px;
    flex-shrink: 0;
    margin-top: 1px;
  }}
  .step-icon.navigation  {{ background: rgba(59,130,246,0.2); }}
  .step-icon.click       {{ background: rgba(124,109,240,0.2); }}
  .step-icon.fill        {{ background: rgba(16,185,129,0.2); }}
  .step-icon.thought     {{ background: rgba(245,158,11,0.2); }}
  .step-icon.error       {{ background: rgba(239,68,68,0.2); }}
  .step-icon.press       {{ background: rgba(107,114,128,0.2); }}
  .step-icon.select      {{ background: rgba(139,92,246,0.2); }}
  .step-icon.hover       {{ background: rgba(99,102,241,0.2); }}
  .step-icon.custom      {{ background: rgba(55,65,81,0.3); }}

  .step-body {{ flex: 1; min-width: 0; }}
  .step-header {{ display: flex; align-items: center; gap: 6px; margin-bottom: 3px; }}
  .step-type {{ font-size: 10px; font-weight: 700; text-transform: uppercase;
                letter-spacing: 0.5px; color: var(--text-muted); }}
  .step-time {{ font-size: 10px; color: var(--text-muted); margin-left: auto; white-space: nowrap; }}
  .step-thought {{
    font-size: 12px; line-height: 1.5; color: var(--text);
    display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical;
    overflow: hidden; word-break: break-word;
  }}
  .step-error {{
    font-size: 11px; color: var(--error); margin-top: 4px;
    max-height: 60px; overflow: auto; white-space: pre-wrap; word-break: break-word;
  }}
  .step-icon.tool_call   {{ background: rgba(20,184,166,0.2); }}
  .step-action {{
    font-size: 11px; color: var(--text-muted);
    font-family: monospace;
    margin-top: 4px;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
</style>
</head>
<body>

<!-- ── Header ── -->
<header>
  <span class="logo">{logo}</span>
  <div class="run-meta">
    <strong id="task-name">Loading…</strong>
    &nbsp;·&nbsp;
    <span id="run-id-label">{run_id}</span>
    &nbsp;·&nbsp;
    <span id="status-label"></span>
  </div>
  {download_button}
</header>

<!-- ── Main layout ── -->
<main>
  <!-- Left pane -->
  <div class="left-pane">
    <div class="screenshot-area" id="screenshot-area">
      <div class="no-screenshot" id="no-screenshot">No screenshot for this step</div>
      <img id="screenshot-img" src="" alt="Agent screenshot" style="display:none" />
      <div class="cursor-ring" id="cursor-ring" style="display:none;"></div>
    </div>

    <!-- Controls -->
    <div class="controls">
      <div class="scrubber-row">
        <span class="time-label" id="time-current">0.0s</span>
        <input type="range" class="scrubber" id="scrubber" min="0" value="0" step="1" />
        <span class="time-label" id="time-total" style="text-align:right">0.0s</span>
      </div>
      <div class="btn-row">
        <button class="play-btn" id="play-btn" title="Play / Pause (Space)">▶</button>
        <button class="btn speed-btn active" data-speed="1">1×</button>
        <button class="btn speed-btn" data-speed="1.5">1.5×</button>
        <button class="btn speed-btn" data-speed="2">2×</button>
        <span class="step-counter" id="step-counter">Step 0 / 0</span>
      </div>
    </div>
  </div>

  <!-- Right pane -->
  <div class="right-pane">
    <div class="pane-header">Agent Thoughts &amp; Actions</div>
    <div class="steps-list" id="steps-list"></div>
  </div>
</main>

<script>
// ── Embedded trace data ──
const TRACE = {safe_json};

// ── State ──
let currentIndex = 0;
let isPlaying = false;
let speed = 1;
let playTimer = null;

const steps = TRACE.steps || [];
const totalMs = TRACE.duration_ms || (steps.length > 0 ? steps[steps.length - 1].timestamp_ms : 0);

// ── DOM refs ──
const scrubber     = document.getElementById('scrubber');
const playBtn      = document.getElementById('play-btn');
const timeCurrent  = document.getElementById('time-current');
const timeTotal    = document.getElementById('time-total');
const stepCounter  = document.getElementById('step-counter');
const screenshotImg = document.getElementById('screenshot-img');
const noScreenshot  = document.getElementById('no-screenshot');
const cursorRing    = document.getElementById('cursor-ring');
const screenshotArea = document.getElementById('screenshot-area');
const stepsList    = document.getElementById('steps-list');
const taskName     = document.getElementById('task-name');
const statusLabel  = document.getElementById('status-label');

// ── Init ──
taskName.textContent = TRACE.task_name || 'Unknown Task';
statusLabel.textContent = TRACE.status || '';
scrubber.max = Math.max(steps.length - 1, 0);
timeTotal.textContent = fmtTime(totalMs);

// Build the step list
steps.forEach((step, i) => {{
  const item = document.createElement('div');
  item.className = 'step-item';
  item.dataset.index = i;

  const iconEl = document.createElement('div');
  iconEl.className = `step-icon ${{step.type || 'custom'}}`;
  iconEl.textContent = iconFor(step.type);

  const body = document.createElement('div');
  body.className = 'step-body';

  const hdr = document.createElement('div');
  hdr.className = 'step-header';

  const typeEl = document.createElement('span');
  typeEl.className = 'step-type';
  typeEl.textContent = step.type || 'step';

  const timeEl = document.createElement('span');
  timeEl.className = 'step-time';
  timeEl.textContent = fmtTime(step.timestamp_ms);

  hdr.appendChild(typeEl);
  hdr.appendChild(timeEl);

  if (step.thought) {{
    const thoughtEl = document.createElement('div');
    thoughtEl.className = 'step-thought';
    thoughtEl.textContent = step.thought;
    body.appendChild(hdr);
    body.appendChild(thoughtEl);
  }} else {{
    body.appendChild(hdr);
  }}

  if (step.action) {{
    const actionEl = document.createElement('div');
    actionEl.className = 'step-action';
    const a = step.action;
    actionEl.textContent = a.url || a.selector || a.text || a.name || '';
    body.appendChild(actionEl);
  }}

  if (step.tool_call) {{
    const callEl = document.createElement('div');
    callEl.className = 'step-action';
    const t = step.tool_call;
    callEl.textContent = `🔧 ${{t.tool_name}}(${{JSON.stringify(t.arguments || {{}})}})`;
    callEl.title = JSON.stringify(t.error || t.result, null, 2) || '';
    body.appendChild(callEl);
  }}

  if (step.metadata && step.metadata.error) {{
    const errEl = document.createElement('div');
    errEl.className = 'step-error';
    errEl.textContent = step.metadata.error;
    body.appendChild(errEl);
  }}

  item.appendChild(iconEl);
  item.appendChild(body);
  item.addEventListener('click', () => goToStep(i));
  stepsList.appendChild(item);
}});

renderStep(0);

// ── Render step ──
function renderStep(index) {{
  if (steps.length === 0) return;
  index = Math.max(0, Math.min(index, steps.length - 1));
  currentIndex = index;
  const step = steps[index];

  // Update scrubber
  scrubber.value = index;
  timeCurrent.textContent = fmtTime(step.timestamp_ms);
  stepCounter.textContent = `Step ${{index + 1}} / ${{steps.length}}`;

  // Update screenshot. Steps without one (thoughts, tool calls) keep showing
  // the most recent frame.
  let shotStep = null;
  for (let i = index; i >= 0 && !shotStep; i--) {{
    if (steps[i].visual && steps[i].visual.screenshot_file) shotStep = steps[i];
  }}
  const screenshotFile = shotStep && shotStep.visual.screenshot_file;
  if (screenshotFile) {{
    screenshotImg.style.display = 'block';
    noScreenshot.style.display = 'none';
    screenshotImg.src = screenshotFile;
  }} else {{
    screenshotImg.style.display = 'none';
    noScreenshot.style.display = '';
  }}

  // Update cursor ring
  const cursor = step.visual && step.visual.cursor;
  const viewport = (step.visual && step.visual.viewport) || {{ width: 1280, height: 720 }};
  if (cursor && screenshotFile) {{
    // Position the cursor ring proportionally over the displayed image
    screenshotImg.onload = () => positionCursor(cursor, viewport);
    if (screenshotImg.complete) positionCursor(cursor, viewport);
    cursorRing.style.display = 'block';
  }} else {{
    cursorRing.style.display = 'none';
  }}

  // Highlight active step in list
  document.querySelectorAll('.step-item').forEach((el, i) => {{
    el.classList.toggle('active', i === index);
  }});
  // Scroll active item into view
  const activeItem = stepsList.querySelector('.step-item.active');
  if (activeItem) activeItem.scrollIntoView({{ block: 'nearest', behavior: 'smooth' }});
}}

function positionCursor(cursor, viewport) {{
  const imgRect = screenshotImg.getBoundingClientRect();
  const areaRect = screenshotArea.getBoundingClientRect();

  // The image may be letterboxed inside the area; compute actual render rect
  const scaleX = imgRect.width / viewport.width;
  const scaleY = imgRect.height / viewport.height;

  const px = (imgRect.left - areaRect.left) + cursor.x * scaleX;
  const py = (imgRect.top  - areaRect.top)  + cursor.y * scaleY;

  cursorRing.style.left = px + 'px';
  cursorRing.style.top  = py + 'px';
}}

function goToStep(index) {{
  stopPlay();
  renderStep(index);
}}

// ── Playback ──
function startPlay() {{
  if (currentIndex >= steps.length - 1) {{ currentIndex = 0; }}
  isPlaying = true;
  playBtn.textContent = '⏸';
  scheduleNext();
}}

function stopPlay() {{
  isPlaying = false;
  playBtn.textContent = '▶';
  if (playTimer) {{ clearTimeout(playTimer); playTimer = null; }}
}}

function scheduleNext() {{
  if (!isPlaying) return;
  const next = currentIndex + 1;
  if (next >= steps.length) {{ stopPlay(); return; }}
  const delay = (steps[next].timestamp_ms - steps[currentIndex].timestamp_ms) / speed;
  playTimer = setTimeout(() => {{
    renderStep(next);
    scheduleNext();
  }}, Math.max(delay, 100));
}}

playBtn.addEventListener('click', () => {{
  isPlaying ? stopPlay() : startPlay();
}});

scrubber.addEventListener('input', () => {{
  stopPlay();
  renderStep(parseInt(scrubber.value));
}});

document.querySelectorAll('.speed-btn').forEach(btn => {{
  btn.addEventListener('click', () => {{
    speed = parseFloat(btn.dataset.speed);
    document.querySelectorAll('.speed-btn').forEach(b => b.classList.toggle('active', b === btn));
  }});
}});

// ── Keyboard navigation ──
document.addEventListener('keydown', e => {{
  if (e.target.tagName === 'INPUT') return;
  if (e.key === 'ArrowRight') goToStep(currentIndex + 1);
  else if (e.key === 'ArrowLeft') goToStep(currentIndex - 1);
  else if (e.key === ' ') {{ e.preventDefault(); isPlaying ? stopPlay() : startPlay(); }}
}});

// ── Helpers ──
function fmtTime(ms) {{
  if (!ms && ms !== 0) return '—';
  const s = ms / 1000;
  return s.toFixed(1) + 's';
}}

function iconFor(type) {{
  const icons = {{
    navigation: '🌐', click: '🖱', fill: '⌨', press: '⌨',
    thought: '💭', tool_call: '🔧', error: '❌', scroll: '↕',
    select: '📋', hover: '🔍', custom: '◉',
  }};
  return icons[type] || '◉';
}}
</script>
</body>
</html>"""


def _make_server(run_dir: Path, player_html: str, port: int) -> ThreadingHTTPServer:
    """Serve player_html at "/" and the run's files below it, on localhost only."""
    page = player_html.encode("utf-8")

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Suppress noisy access logs

        def do_GET(self):
            if self.path.split("?")[0] != "/":
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    class Server(ThreadingHTTPServer):
        # On Windows, address reuse would let two servers share one port.
        allow_reuse_address = sys.platform != "win32"

        def handle_error(self, request, client_address):
            # Browsers drop image requests when you skip between steps quickly.
            if not isinstance(sys.exc_info()[1], ConnectionError):
                super().handle_error(request, client_address)

    return Server(("127.0.0.1", port), partial(Handler, directory=str(run_dir)))


def _start_local_server(
    run_dir: Path,
    player_html: str,
    port: int,
    run_id: str,
    no_browser: bool,
) -> None:
    """Run the local player. Blocks until Ctrl+C."""
    try:
        httpd = _make_server(run_dir, player_html, port)
    except OSError as exc:
        click.echo(f"Error: cannot use port {port} ({exc}). Try --port {port + 1}.", err=True)
        sys.exit(1)
    url = f"http://localhost:{port}"

    say("\n🎬 AgentRecordz Local Player")
    say(f"   Run:  {run_id}")
    say(f"   URL:  {url}")
    say("   Press Ctrl+C to stop.\n")
    sys.stdout.flush()

    if not no_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        say("\nServer stopped.")
    finally:
        httpd.server_close()


def _saved_runs(base: Path) -> List[Path]:
    """Run folders under `base`, newest first."""
    if not base.is_dir():
        return []
    return sorted(
        (d for d in base.iterdir() if d.is_dir() and (d / "trace.json").exists()),
        key=lambda d: (d / "trace.json").stat().st_mtime,
        reverse=True,
    )


# ---------------------------------------------------------------------------
# `agentrecordz mcp`
# ---------------------------------------------------------------------------

@cli.command("setup")
@click.argument("agent", type=click.Choice(["claude-code", "codex", "antigravity"]))
@click.option("--project", type=click.Path(file_okay=False), help="Folder to set up (default: this folder).")
@click.option("--user", "everywhere", is_flag=True, help="Set up for all your folders instead.")
@click.option("--always", is_flag=True, help="Also tell the agent to record every browser task.")
@click.option("--dry-run", is_flag=True, help="Show what would change.")
def setup(agent: str, project: Optional[str], everywhere: bool, always: bool, dry_run: bool):
    """Connect a coding agent (claude-code, codex, antigravity) to AgentRecordz."""
    from agentrecordz.setup_agents import Installer, SetupError, check_ready

    if everywhere and project:
        raise click.UsageError("Use either --project or --user, not both.")
    try:
        check_ready()
        folder = None if everywhere else Path(project or ".").expanduser().resolve()
        if folder is not None and not folder.is_dir():
            raise SetupError(f"Not a folder: {folder}")
        Installer(folder, dry_run).run(agent, always)
    except SetupError as exc:
        click.echo(f"Error: {exc}", err=True)
        sys.exit(1)
    say("\nDone. Restart the agent, then ask it to record a browser session.")
    say("Check the connection any time with:  agentrecordz doctor")


@cli.command("export")
@click.argument("run", required=False)
@click.option("--format", "fmt", type=click.Choice(["html", "zip"]), default="html", show_default=True,
              help="html: one file anyone can open. zip: bundle for `agentrecordz view`.")
@click.option("--output", "-o", type=click.Path(dir_okay=False), help="File to write.")
@click.option("--runs-dir", "-d", default=default_runs_dir, show_default=True,
              help="Base directory containing run folders.")
def export(run: Optional[str], fmt: str, output: Optional[str], runs_dir: str):
    """Save a run as a single file to keep or send (default: the most recent run)."""
    with tempfile.TemporaryDirectory(prefix="agentrecordz-") as scratch:
        run_dir = _find_run(run, runs_dir, Path(scratch))
        run_id = TraceRun.from_json((run_dir / "trace.json").read_text(encoding="utf-8")).run_id
        target = Path(output or f"{run_id}.{fmt}")
        if fmt == "html":
            target.write_text(_build_player_html(run_id, run_dir / "trace.json", embed=True), encoding="utf-8")
        else:
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
                bundle.write(run_dir / "trace.json", "trace.json")
                for shot in sorted((run_dir / "screenshots").glob("step_*")):
                    bundle.write(shot, f"screenshots/{shot.name}")
    opener = "Double-click it to open the replay" if fmt == "html" else f"Replay it with: agentrecordz view {target}"
    say(f"Saved {target.resolve()}\n{opener}")


def _lists_server(path: Path) -> bool:
    """Does this agent config file register the agentrecordz MCP server?"""
    try:
        text = path.read_text(encoding="utf-8-sig")
        if path.suffix == ".toml":
            return "[mcp_servers.agentrecordz]" in text
        return "agentrecordz" in (json.loads(text).get("mcpServers") or {})
    except (OSError, ValueError):
        return False


@cli.command("doctor")
def doctor():
    """Check the installation and which agents are connected."""
    import importlib.util

    problems = 0

    def report(ok: bool, text: str, hint: str = "") -> None:
        nonlocal problems
        problems += 0 if ok else 1
        say(f"  {'OK  ' if ok else 'FAIL'} {text}" + (f"\n       -> {hint}" if hint and not ok else ""))

    say("AgentRecordz doctor")
    report(sys.version_info >= (3, 9), f"Python {sys.version.split()[0]}", "Python 3.9 or newer is needed")
    have = lambda name: importlib.util.find_spec(name) is not None  # noqa: E731
    report(have("playwright"), "Playwright installed",
           'python -m pip install "./packages/sdk-python[playwright]"')
    if have("playwright"):
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as pw:
                pw.chromium.launch().close()
            report(True, "Chromium browser launches")
        except Exception as exc:
            report(False, "Chromium browser launches", f"python -m playwright install chromium ({str(exc).splitlines()[0][:70]})")
    if sys.version_info >= (3, 10):
        report(have("mcp"), "MCP support installed (coding agents)", 'python -m pip install "./packages/sdk-python[mcp]"')
    else:
        say("  --   MCP support needs Python 3.10+ (not needed for Playwright scripts)")
    runs = Path(default_runs_dir())
    say(f"  --   Recordings are read from {runs} ({len(_saved_runs(runs))} found)")

    home, here = Path.home(), Path.cwd()
    places = {
        "Claude Code": [here / ".mcp.json", home / ".claude.json"],
        "Codex": [here / ".codex" / "config.toml", home / ".codex" / "config.toml"],
        "Antigravity": [here / ".agents" / "mcp_config.json", home / ".gemini" / "config" / "mcp_config.json"],
    }
    for agent, files in places.items():
        found = [f for f in files if _lists_server(f)]
        say(f"  {'OK  ' if found else '--  '} {agent}: " + (f"connected ({found[0]})" if found else "not set up here"))
    sys.exit(1 if problems else 0)


@cli.command("mcp")
def mcp_command():
    """Run the MCP server (used by Claude Code, Codex, Antigravity)."""
    from agentrecordz.mcp_server import main

    main()


# ---------------------------------------------------------------------------
# `agentrecordz list`
# ---------------------------------------------------------------------------

@cli.command("list")
@click.option(
    "--runs-dir", "-d",
    default=default_runs_dir,
    show_default=True,
    help="Base directory containing run folders.",
)
def list_runs(runs_dir: str):
    """List all locally saved runs."""
    runs = _saved_runs(Path(runs_dir))
    if not runs:
        click.echo(f"No runs found in {runs_dir}.")
        return

    click.echo(f"\n{'RUN ID':<30} {'TASK':<35} {'STATUS':<12} {'STEPS':>5}")
    say("─" * 85)
    for run_dir in runs:
        try:
            trace = TraceRun.from_json((run_dir / "trace.json").read_text(encoding="utf-8"))
            task = (trace.task_name or "")[:34]
            say(
                f"{trace.run_id:<30} {task:<35} {trace.status.value:<12} {len(trace.steps):>5}"
            )
        except Exception:
            click.echo(f"{run_dir.name:<30} {'(unreadable)':<35}")
    click.echo()


# ---------------------------------------------------------------------------
# `agentrecordz info <run_id>`
# ---------------------------------------------------------------------------

@cli.command("info")
@click.argument("run_id")
@click.option(
    "--runs-dir", "-d",
    default=default_runs_dir,
    show_default=True,
)
def info(run_id: str, runs_dir: str):
    """Print run metadata as formatted JSON."""
    run_dir = Path(runs_dir) / run_id
    trace_path = run_dir / "trace.json"
    if not trace_path.exists():
        click.echo(f"Error: Run '{run_id}' not found.", err=True)
        sys.exit(1)
    say(trace_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    cli()
