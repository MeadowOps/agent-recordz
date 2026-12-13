"""Allow `python -m agentrecordz ...` when the console script is unavailable."""

from agentrecordz.cli import cli

cli(prog_name="agentrecordz")
