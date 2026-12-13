"""
Integration tests against a real headless Chromium.

Skipped automatically if Playwright or its browser is not installed:
    pip install -e ".[playwright,dev]" && playwright install chromium
"""

from __future__ import annotations

import asyncio
import json

import pytest

import agentrecordz
from agentrecordz.schema import RunStatus, StepType

sync_api = pytest.importorskip("playwright.sync_api")

PAGE = """
<input id="user" name="user">
<input id="pw" type="password">
<button onclick="document.body.dataset.done = '1'">Go</button>
"""


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            instance = pw.chromium.launch()
        except Exception as exc:
            pytest.skip(f"Chromium not available: {exc}")
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    tab = browser.new_page()
    tab.set_content(PAGE)
    yield tab
    tab.close()


def actions(session):
    return [s for s in session.run.steps if s.action and s.action.name != "final_state"]


def test_page_and_locator_actions_are_recorded(page, tmp_path):
    with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
        page.fill("#user", "ada")
        page.get_by_role("button", name="Go").click()
        page.locator("#user").press("Tab")

    assert [s.type for s in actions(session)] == [StepType.fill, StepType.click, StepType.press]
    assert actions(session)[0].action.text == "ada"
    assert actions(session)[1].visual.cursor is not None
    assert session.run.steps[-1].action.name == "final_state"
    for step in session.run.steps:
        assert (tmp_path / session.run_id / step.visual.screenshot_file).is_file()


def test_password_is_never_written_to_disk(page, tmp_path):
    with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
        page.fill("#pw", "hunter2-secret")
        page.locator("#pw").fill("hunter2-secret")

    assert [s.action.text for s in actions(session)] == ["[redacted]", "[redacted]"]
    assert "hunter2" not in (tmp_path / session.run_id / "trace.json").read_text(encoding="utf-8")


def test_late_fields_are_inspected_not_blindly_redacted(page, tmp_path):
    page.set_content(
        "<script>setTimeout(() => document.body.innerHTML = '<input id=late>', 1200)</script>"
    )
    with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
        page.fill("#late", "ordinary text")

    assert actions(session)[0].action.text == "ordinary text"


def test_characters_pressed_into_a_password_field_are_redacted(page, tmp_path):
    with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
        page.press("#pw", "z")
        page.press("#pw", "Enter")
        page.press("#user", "a")

    assert [s.action.key for s in actions(session)] == ["[redacted]", "Enter", "a"]


def test_page_closed_inside_the_block(browser, tmp_path, capsys):
    tab = browser.new_page()
    tab.set_content(PAGE)
    with agentrecordz.record("t", page=tab, output_dir=str(tmp_path)) as session:
        tab.get_by_role("button").click()
        tab.close()

    assert session.run.status == RunStatus.success
    assert "Warning" not in capsys.readouterr().err


def test_capture_input_text_false(page, tmp_path):
    with agentrecordz.record(
        "t", page=page, output_dir=str(tmp_path), capture_input_text=False
    ) as session:
        page.fill("#user", "ada")

    assert actions(session)[0].action.text == "[redacted]"


def test_failed_action_is_recorded_and_reraised(page, tmp_path):
    with pytest.raises(sync_api.TimeoutError):
        with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
            page.click("#missing", timeout=300)

    assert session.run.status == RunStatus.error
    failed = actions(session)[0]
    assert "Timeout" in failed.metadata["error"]
    assert session.run.steps[-1].type == StepType.error


def test_methods_restored_and_other_pages_ignored(browser, page, tmp_path):
    other = browser.new_page()
    other.set_content(PAGE)
    original = type(page.locator("html")).click

    with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
        other.get_by_role("button").click()

    assert session.run.steps == []
    assert "click" not in page.__dict__
    assert type(page.locator("html")).click is original
    other.close()


# The sync fixture keeps an event loop running on this thread, so the async
# example runs in a thread of its own.
def test_async_api(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from playwright.async_api import async_playwright

    async def scenario():
        async with async_playwright() as pw:
            instance = await pw.chromium.launch()
            tab = await instance.new_page()
            await tab.set_content(PAGE)

            with pytest.raises(TypeError, match="async with"):
                with agentrecordz.record("t", page=tab, output_dir=str(tmp_path)):
                    pass

            async with agentrecordz.record("t", page=tab, output_dir=str(tmp_path)) as session:
                await tab.fill("#pw", "hunter2-secret")
                await tab.get_by_role("button").click()
            await instance.close()
            return session

    with ThreadPoolExecutor(1) as pool:
        session = pool.submit(asyncio.run, scenario()).result()

    data = json.loads((tmp_path / session.run_id / "trace.json").read_text(encoding="utf-8"))
    assert [s["type"] for s in data["steps"]] == ["fill", "click", "custom"]
    assert data["steps"][0]["action"]["text"] == "[redacted]"


def test_locator_selectors_are_readable(page, tmp_path):
    with agentrecordz.record("t", page=page, output_dir=str(tmp_path)) as session:
        page.get_by_role("button", name="Go").click()

    assert actions(session)[0].action.selector == 'role=button[name="Go"]'
