"""
AgentRecordz Python SDK — Loom for AI Agents.

Public API:
    agentrecordz.record(task_name, page=None) -> RecordSession
    session.log_thought(text, metadata=None)
    session.log_tool_call(tool_name, arguments=None, result=None)
    session.log_action(action_name, screenshot=None, ...)
"""

from agentrecordz.recorder import RecordSession, record

__all__ = ["RecordSession", "record"]
__version__ = "0.1.0"
