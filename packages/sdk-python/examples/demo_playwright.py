"""
demo_playwright.py — AgentRecordz demo script using Playwright.

Demonstrates the 3-line integration pattern:
    1. Create a page with Playwright
    2. Wrap it with agentrecordz.record()
    3. Use session.log_thought() to emit reasoning steps

This script records a real Wikipedia search and saves the bundle locally.

Usage:
    # Install dependencies first:
    pip install agentrecordz playwright
    playwright install chromium

    # Run the demo:
    python examples/demo_playwright.py

    # View the replay offline:
    agentrecordz view <printed-run-id>
"""

import sys
from pathlib import Path

# Allow running directly from the repo without installing the package
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import sync_playwright  # noqa: E402

import agentrecordz  # noqa: E402
from agentrecordz.console import say  # noqa: E402

TASK_NAME = "Search Wikipedia for Artificial Intelligence"


def main() -> None:
    say(f"\n🎬 AgentRecordz Demo — {TASK_NAME}")
    say("=" * 55)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 720})

        # ── 3-line integration ──────────────────────────────────────────
        with agentrecordz.record(task_name=TASK_NAME, page=page) as session:

            session.log_thought(
                "Opening Wikipedia homepage to begin the search task."
            )
            page.goto("https://www.wikipedia.org")

            session.log_thought(
                "Wikipedia loaded. Locating the main search input field."
            )
            page.fill("input#searchInput", "Artificial Intelligence")

            session.log_thought(
                "Typed 'Artificial Intelligence' into the search box. "
                "Now clicking the search button to navigate to the article."
            )
            page.get_by_role("button", name="Search").click()

            # Wait for the article to load
            page.wait_for_load_state("networkidle", timeout=15_000)

            session.log_thought(
                "Article page loaded. Capturing the final state to confirm "
                "the agent successfully navigated to the Wikipedia article."
            )

        # ── Run complete — session printed the path and view command ────

        say(f"\n✨ Demo complete! Run ID: {session.run_id}")
        say(f"   Steps recorded: {len(session.run.steps)}")
        say(f"   Duration:       {session.run.duration_ms}ms")

        browser.close()


if __name__ == "__main__":
    main()
