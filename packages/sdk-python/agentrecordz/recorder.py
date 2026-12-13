"""
recorder.py — RecordSession context manager (the core SDK entry point).

Usage:
    with agentrecordz.record(task_name="My Task", page=page) as session:
        session.log_thought("Navigating to portal")
        page.goto("https://example.com")

With the async Playwright API, use `async with` instead.
"""

from __future__ import annotations

import asyncio
import json
import sys
import traceback
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from agentrecordz.console import say
from agentrecordz.exporter import LocalExporter
from agentrecordz.schema import (
    ActionData,
    AgentFramework,
    CursorPosition,
    RunStatus,
    StepType,
    ToolCall,
    TraceRun,
    TraceStep,
    Viewport,
    VisualCapture,
)

REDACTED = "[redacted]"

_ACTION_TYPES = {
    "goto": StepType.navigation,
    "navigate": StepType.navigation,
    "click": StepType.click,
    "dblclick": StepType.click,
    "fill": StepType.fill,
    "type": StepType.fill,
    "press": StepType.press,
    "scroll": StepType.scroll,
    "select_option": StepType.select,
    "hover": StepType.hover,
}


def _json_safe(value: Any) -> Any:
    """Make arbitrary agent data serialisable, so one odd object cannot lose a trace."""
    if value is None:
        return None
    try:
        return json.loads(json.dumps(value, default=str))
    except (TypeError, ValueError):
        return str(value)


class RecordSession:
    """
    Context manager that records an AI agent session into a TraceRun.

    Attributes:
        run (TraceRun): The in-progress trace. Access after the context
            exits to inspect the recorded steps.
        run_id (str): Shorthand for run.run_id.
    """

    def __init__(
        self,
        task_name: str,
        page: Any = None,
        framework: AgentFramework = AgentFramework.custom,
        tags: Optional[List[str]] = None,
        output_dir: Optional[str] = None,
        capture_input_text: bool = True,
    ) -> None:
        self._page = page
        self._output_dir = output_dir
        self._capture_input_text = capture_input_text
        self._secrets: set = set()
        self._exporter: Optional[LocalExporter] = None
        self._hook: Any = None

        # Build the TraceRun upfront so callers can reference run.run_id early
        self.run = TraceRun(
            run_id=f"run_{uuid.uuid4().hex[:10]}",
            task_name=task_name,
            framework=framework,
            status=RunStatus.running,
            started_at=datetime.now(timezone.utc),
            tags=list(tags or []),
        )

    # ------------------------------------------------------------------
    # Context manager protocol
    # ------------------------------------------------------------------

    def __enter__(self) -> "RecordSession":
        if self._page is not None:
            from agentrecordz.interceptors.playwright_hook import is_async_page

            if is_async_page(self._page):
                raise TypeError("This is an async Playwright page: use `async with`.")
        self._start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        shot = self._hook.screenshot() if self._wants_final_shot() else None
        self._finish(exc_type, exc_val, exc_tb, shot)
        return False  # Never suppress the agent's exceptions.

    async def __aenter__(self) -> "RecordSession":
        self._start()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        shot = None
        if self._wants_final_shot():
            from agentrecordz.interceptors.playwright_hook import AsyncPlaywrightHook

            if isinstance(self._hook, AsyncPlaywrightHook):
                shot = await self._hook.screenshot()
            else:
                shot = self._hook.screenshot()
        # Disk writes and the optional upload are blocking.
        await asyncio.get_running_loop().run_in_executor(
            None, self._finish, exc_type, exc_val, exc_tb, shot
        )
        return False

    # ------------------------------------------------------------------
    # Public logging API
    # ------------------------------------------------------------------

    def log_thought(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TraceStep:
        """
        Emit an agent reasoning/thought step.

        Args:
            text: The agent's chain-of-thought text.
            metadata: Optional key-value metadata to attach to the step.
        """
        return self._append(type=StepType.thought, thought=text, metadata=_json_safe(metadata))

    def log_tool_call(
        self,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        result: Any = None,
        error: Optional[str] = None,
        thought: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TraceStep:
        """Record an LLM tool/function call and what it returned."""
        call = ToolCall(
            tool_name=tool_name,
            arguments=_json_safe(arguments or {}),
            result=_json_safe(result),
            error=error,
        )
        return self._append(
            type=StepType.tool_call,
            thought=thought,
            tool_call=call,
            metadata=_json_safe(metadata),
        )

    def log_action(
        self,
        action_name: str,
        thought: Optional[str] = None,
        screenshot: Optional[bytes] = None,
        cursor_x: Optional[float] = None,
        cursor_y: Optional[float] = None,
        selector: Optional[str] = None,
        url: Optional[str] = None,
        text: Optional[str] = None,
        key: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        step_type: StepType = StepType.custom,
    ) -> TraceStep:
        """
        Record an action. Used by the interceptors, and available for anything
        they do not cover.

        Args:
            action_name: What happened (e.g. "click", "fill").
            thought: Optional reasoning text to attach.
            screenshot: Raw image bytes for this step.
            cursor_x, cursor_y: Click target coordinates (pixels).
            selector: CSS/XPath selector used.
            url: Target URL (for navigation).
            text: Text typed.
            key: Key pressed.
            metadata: Arbitrary key-value data.
            step_type: Override the type inferred from action_name.
        """
        if step_type == StepType.custom:
            step_type = _ACTION_TYPES.get(action_name, StepType.custom)

        cursor = None
        if cursor_x is not None and cursor_y is not None:
            cursor = CursorPosition(x=cursor_x, y=cursor_y)

        screenshot_file = None
        if screenshot is not None and self._exporter:
            screenshot_file = self._exporter.save_screenshot(screenshot, len(self.run.steps))

        return self._append(
            type=step_type,
            thought=thought,
            action=ActionData(
                name=action_name,
                url=url,
                selector=selector,
                text=text,
                key=key,
                coordinates=cursor,
            ),
            visual=VisualCapture(
                screenshot_file=screenshot_file,
                viewport=self._get_viewport(),
                cursor=cursor,
            ),
            metadata=_json_safe(metadata),
        )

    def checkpoint(self) -> None:
        """Write trace.json now, so a killed process does not lose the run."""
        if self._exporter:
            self._exporter.finalize()

    def switch_page(self, page: Any) -> None:
        """Record a different Playwright page (such as a new tab) from now on."""
        if self._hook is not None:
            self._hook.detach()
        self._page = page
        self._hook = type(self._hook)(session=self, page=page)
        self._hook.attach()

    # ------------------------------------------------------------------
    # Redaction (used by the interceptors)
    # ------------------------------------------------------------------

    def protect(self, text: str, sensitive: bool) -> str:
        """Return what may be stored for text typed into a field."""
        if sensitive and text:
            self._secrets.add(text)
        return REDACTED if sensitive or not self._capture_input_text else text

    def scrub(self, message: str) -> str:
        """Remove previously redacted values from error messages and tracebacks."""
        for secret in self._secrets:
            if len(secret) >= 3:
                message = message.replace(secret, REDACTED)
        return message

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def run_id(self) -> str:
        return self.run.run_id

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _append(self, **fields: Any) -> TraceStep:
        step = TraceStep(step_index=len(self.run.steps), timestamp_ms=self._elapsed_ms(), **fields)
        self.run.add_step(step)
        return step

    def _start(self) -> None:
        self._exporter = LocalExporter(self.run, output_dir=self._output_dir)
        self._exporter.setup()

        if self._page is not None:
            from agentrecordz.interceptors.playwright_hook import (
                AsyncPlaywrightHook,
                PlaywrightHook,
                is_async_page,
            )

            hook_class = AsyncPlaywrightHook if is_async_page(self._page) else PlaywrightHook
            self.run.framework = AgentFramework.playwright
            self._hook = hook_class(session=self, page=self._page)
            self._hook.attach()

    def _wants_final_shot(self) -> bool:
        """Click screenshots are taken before the click, so capture where it ended up."""
        return self._hook is not None and any(s.action for s in self.run.steps)

    def _finish(self, exc_type: Any, exc_val: Any, exc_tb: Any, final_shot: Any) -> None:
        if self._hook is not None:
            self._hook.detach()

        try:
            if final_shot is not None:
                self.log_action("final_state", screenshot=final_shot)

            if exc_type is None:
                self.run.status = RunStatus.success
            elif not issubclass(exc_type, Exception):  # KeyboardInterrupt, cancellation
                self.run.status = RunStatus.cancelled
            else:
                tb_str = self.scrub(
                    "".join(traceback.format_exception(exc_type, exc_val, exc_tb))
                )
                self.run.error_message = tb_str
                self.run.status = RunStatus.error
                self._append(type=StepType.error, thought=f"Agent crashed:\n{tb_str}")

            ended = datetime.now(timezone.utc)
            self.run.ended_at = ended
            self.run.duration_ms = int((ended - self.run.started_at).total_seconds() * 1000)
            self._exporter.finalize()
        except Exception as exc:
            # A recording problem must not replace the agent's own exception.
            say(f"[AgentRecordz] Could not save the recording: {exc}", file=sys.stderr)
            return

        say(f"\n✅ Recording saved → {self._exporter.run_dir}")
        suffix = f' --runs-dir "{self._output_dir}"' if self._output_dir else ""
        say(f"🔗 View locally:  agentrecordz view {self.run.run_id}{suffix}\n")

    def _elapsed_ms(self) -> int:
        """Return milliseconds since the session started."""
        now = datetime.now(timezone.utc)
        return int((now - self.run.started_at).total_seconds() * 1000)

    def _get_viewport(self) -> Viewport:
        """Return the current browser viewport, or a default."""
        if self._page is not None:
            try:
                vp = self._page.viewport_size
                if vp:
                    return Viewport(width=vp["width"], height=vp["height"])
            except Exception:
                pass
        return Viewport()


# ---------------------------------------------------------------------------
# Public factory function
# ---------------------------------------------------------------------------

def record(
    task_name: str,
    page: Any = None,
    framework: AgentFramework = AgentFramework.custom,
    tags: Optional[List[str]] = None,
    output_dir: Optional[str] = None,
    capture_input_text: bool = True,
) -> RecordSession:
    """
    Create and return a RecordSession context manager.

    Args:
        task_name: Human-readable name for this agent run.
        page: Optional Playwright Page (sync or async) to auto-instrument.
        framework: Framework hint (set automatically when a page is passed).
        tags: Optional list of string tags to attach to the run.
        output_dir: Override the default `.agentrecordz/runs/` output directory.
        capture_input_text: Set False to store no typed text at all. Password
            and card fields are redacted either way.

    Example:
        with agentrecordz.record("Book Flight", page=page) as session:
            session.log_thought("Searching for flights")
            page.goto("https://flights.example.com")
    """
    return RecordSession(
        task_name=task_name,
        page=page,
        framework=framework,
        tags=tags,
        output_dir=output_dir,
        capture_input_text=capture_input_text,
    )
