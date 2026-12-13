"""
demo_no_browser.py — AgentRecordz demo for non-Playwright agents.

Shows how to use the SDK without a browser:
  - Log LLM reasoning steps manually
  - Log arbitrary tool calls
  - Works with any AI framework (LangChain, raw OpenAI, etc.)

Usage:
    python examples/demo_no_browser.py
    agentrecordz view <printed-run-id>
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import agentrecordz  # noqa: E402
from agentrecordz.console import say  # noqa: E402


def main() -> None:
    say("\n🎬 AgentRecordz Generic Agent Demo")
    say("=" * 40)

    with agentrecordz.record(
        task_name="Analyze Q3 Sales Report",
        tags=["demo", "no-browser"],
    ) as session:

        session.log_thought(
            "Received task: analyze Q3 sales report and identify top-performing regions."
        )
        time.sleep(0.1)

        session.log_thought(
            "Deciding to fetch the report from the internal data warehouse first."
        )
        time.sleep(0.05)

        session.log_tool_call(
            "data_warehouse_api",
            arguments={"quarter": "Q3", "year": 2026, "regions": "all"},
            result={"rows": 1428},
            thought="Calling the data warehouse API to retrieve Q3 sales data.",
        )

        time.sleep(0.1)

        session.log_thought(
            "Report fetched. 1,428 rows returned. "
            "Identifying top 3 regions by revenue: APAC ($4.2M), NA ($3.8M), EMEA ($2.1M)."
        )
        time.sleep(0.05)

        session.log_thought(
            "APAC is the highest-performing region. "
            "Preparing a summary with YoY growth metrics for the manager."
        )
        time.sleep(0.05)

        session.log_tool_call(
            "report_generator",
            arguments={"format": "markdown"},
            result="Q3 summary written to /reports/q3_2026_summary.md",
            thought="Calling the report generator to produce a markdown summary.",
        )

    say(f"\n✨ Demo complete — {len(session.run.steps)} steps recorded")


if __name__ == "__main__":
    main()
