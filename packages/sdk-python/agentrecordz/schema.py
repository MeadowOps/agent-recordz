"""
schema.py — Pydantic models for the AgentRecordz trace.json format (v1.0.0).

Every recorded run produces a TraceRun object that is serialized to trace.json.
The schema is intentionally open and versioned so external tools can consume it.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class StepType(str, Enum):
    navigation = "navigation"
    click = "click"
    fill = "fill"
    press = "press"
    scroll = "scroll"
    select = "select"
    hover = "hover"
    thought = "thought"
    tool_call = "tool_call"
    error = "error"
    custom = "custom"


class RunStatus(str, Enum):
    running = "running"
    success = "success"
    error = "error"
    cancelled = "cancelled"


class AgentFramework(str, Enum):
    playwright = "playwright"
    browser_use = "browser_use"
    langchain = "langchain"
    langgraph = "langgraph"
    custom = "custom"


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class CursorPosition(BaseModel):
    """Pixel coordinates of the agent's cursor/click target."""
    x: float
    y: float


class Viewport(BaseModel):
    """Browser viewport dimensions at time of capture."""
    width: int = 1280
    height: int = 720


class VisualCapture(BaseModel):
    """Screenshot and cursor metadata for a step."""
    screenshot_file: Optional[str] = None  # e.g. "step_000.webp"
    viewport: Viewport = Field(default_factory=Viewport)
    cursor: Optional[CursorPosition] = None


class ActionData(BaseModel):
    """
    Flexible action payload. Known fields are typed; extra fields are
    preserved via model_config extra='allow'.
    """
    model_config = {"extra": "allow"}

    name: str  # e.g. "click", "goto", "fill", "press"
    url: Optional[str] = None
    selector: Optional[str] = None
    text: Optional[str] = None
    key: Optional[str] = None
    coordinates: Optional[CursorPosition] = None
    extra: Optional[Dict[str, Any]] = None


class ToolCall(BaseModel):
    """Captures an LLM tool/function call and its result."""
    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Any] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Core step model
# ---------------------------------------------------------------------------

class TraceStep(BaseModel):
    """A single recorded agent step."""
    step_index: int
    timestamp_ms: int  # Milliseconds since run start
    type: StepType
    thought: Optional[str] = None  # Agent's reasoning text
    action: Optional[ActionData] = None
    tool_call: Optional[ToolCall] = None
    visual: Optional[VisualCapture] = None
    metadata: Optional[Dict[str, Any]] = None  # Custom key-value pairs


# ---------------------------------------------------------------------------
# Top-level run model
# ---------------------------------------------------------------------------

class TraceRun(BaseModel):
    """
    Root model for a complete AgentRecordz recording.
    Serialized to trace.json inside every run bundle.
    """
    version: str = "1.0.0"
    run_id: str
    task_name: str
    framework: AgentFramework = AgentFramework.custom
    status: RunStatus = RunStatus.running
    started_at: datetime
    ended_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    tags: List[str] = Field(default_factory=list)
    steps: List[TraceStep] = Field(default_factory=list)
    error_message: Optional[str] = None

    # ---------------------------------------------------------------------------
    # Convenience helpers
    # ---------------------------------------------------------------------------

    def add_step(self, step: TraceStep) -> None:
        """Append a step and keep step_index in sync."""
        step.step_index = len(self.steps)
        self.steps.append(step)

    def to_json(self, indent: int = 2) -> str:
        """Serialize to a nicely formatted JSON string."""
        return self.model_dump_json(indent=indent)

    @classmethod
    def from_json(cls, json_str: str) -> "TraceRun":
        """Deserialize from a JSON string."""
        return cls.model_validate_json(json_str)
