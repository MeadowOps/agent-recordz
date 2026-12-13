"""
playwright_hook.py — Auto-instruments Playwright to capture agent actions.

Both styles of Playwright code are captured, for the sync and async APIs:

    page.click("#go")                         # Page methods
    page.get_by_role("button").click()        # Locator methods

Click-like actions are screenshotted *before* they run, so the cursor ring lines
up with the element even when the click navigates away. Everything else is
screenshotted after it runs. Failed actions are recorded and re-raised.

Not captured: ``page.mouse``, ``page.keyboard`` and ElementHandle methods.
Record those yourself with ``session.log_action(...)``.
"""

from __future__ import annotations

import inspect
import re
import sys
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from agentrecordz.console import say
from agentrecordz.schema import StepType

if TYPE_CHECKING:
    from agentrecordz.recorder import RecordSession

_STEP_TYPES: Dict[str, StepType] = {
    "goto": StepType.navigation,
    "reload": StepType.navigation,
    "go_back": StepType.navigation,
    "go_forward": StepType.navigation,
    "click": StepType.click,
    "dblclick": StepType.click,
    "tap": StepType.click,
    "check": StepType.click,
    "uncheck": StepType.click,
    "fill": StepType.fill,
    "clear": StepType.fill,
    "type": StepType.fill,
    "press_sequentially": StepType.fill,
    "press": StepType.press,
    "hover": StepType.hover,
    "select_option": StepType.select,
}

_PAGE_METHODS = (
    "goto", "reload", "go_back", "go_forward",
    "click", "dblclick", "tap", "check", "uncheck",
    "fill", "type", "press", "hover", "select_option",
)
_LOCATOR_METHODS = (
    "click", "dblclick", "tap", "check", "uncheck",
    "fill", "clear", "type", "press_sequentially", "press", "hover", "select_option",
)

_BEFORE_SHOT = {"click", "dblclick", "tap", "check", "uncheck"}
_WITH_CURSOR = _BEFORE_SHOT | {"hover", "fill", "type", "press_sequentially", "select_option"}
_TEXT_ENTRY = {"fill", "type", "press_sequentially"}

# How long to wait for an element when working out where it is on screen.
_LOCATE_TIMEOUT_MS = 500
# Longer for fields being typed into: if a field cannot be inspected its text is
# redacted, so give slow pages time to show it.
_INSPECT_TIMEOUT_MS = 5000

_IS_SENSITIVE_JS = """el => {
    const hint = [el.type, el.name, el.id, el.autocomplete].join(' ').toLowerCase();
    return /passw|passwd|secret|token|cc-number|cc-csc|cvv|one-time-code/.test(hint);
}"""


def is_async_page(page: Any) -> bool:
    """True if `page` comes from playwright.async_api."""
    return inspect.iscoroutinefunction(getattr(page, "goto", None))


def _describe(locator: Any) -> str:
    """Extract the readable selector from a Locator's repr."""
    match = re.search(r"selector=(['\"])(.*)\1>$", repr(locator))
    selector = match.group(2) if match else repr(locator)
    # get_by_label("Email") reads internally as internal:label="Email"i
    selector = selector.replace("internal:", "")
    return re.sub(r'(?<=")[is](?=\]|$| >>)', "", selector)


def _first_arg(args: tuple, kwargs: dict, *names: str) -> Any:
    if args:
        return args[0]
    for name in names:
        if name in kwargs:
            return kwargs[name]
    return None


def _parse_call(
    method: str, args: tuple, kwargs: dict, selector: Optional[str]
) -> Dict[str, Optional[str]]:
    """
    Normalise a Page or Locator call into {url, selector, text, key}.

    `selector` is already set for Locator calls; for Page calls it is the first
    positional argument.
    """
    info: Dict[str, Optional[str]] = {"url": None, "selector": selector, "text": None, "key": None}

    if method == "goto":
        info["url"] = _first_arg(args, kwargs, "url")
        return info
    if method in ("reload", "go_back", "go_forward"):
        return info

    if selector is None:
        info["selector"] = _first_arg(args, kwargs, "selector")
        args = args[1:]

    if method in _TEXT_ENTRY:
        value = _first_arg(args, kwargs, "value", "text")
        info["text"] = None if value is None else str(value)
    elif method == "press":
        info["key"] = _first_arg(args, kwargs, "key")
    elif method == "select_option":
        value = _first_arg(args, kwargs, "value", "label", "index")
        info["text"] = None if value is None else str(value)
    return info


def _is_typed_character(method: str, info: dict) -> bool:
    """press("a") types a character; press("Enter") does not."""
    return method == "press" and len(info["key"] or "") == 1


def _center(bbox: Optional[dict]) -> Tuple[Optional[float], Optional[float]]:
    if not bbox:
        return None, None
    return bbox["x"] + bbox["width"] / 2, bbox["y"] + bbox["height"] / 2


def _warn(message: str) -> None:
    say(f"[AgentRecordz] Warning: {message}", file=sys.stderr)


class PlaywrightHook:
    """Records actions made on one Playwright (sync API) Page and its Locators."""

    def __init__(self, session: "RecordSession", page: Any) -> None:
        self._session = session
        self._page = page
        self._patched: List[Tuple[str, bool, Any]] = []

    # ------------------------------------------------------------------
    # Attach / detach
    # ------------------------------------------------------------------

    def attach(self) -> None:
        """Wrap the page's action methods and start watching its Locators."""
        for name in _PAGE_METHODS:
            original = getattr(self._page, name, None)
            if original is None:
                continue
            had_own = name in getattr(self._page, "__dict__", {})
            self._patched.append((name, had_own, original))
            setattr(self._page, name, self._wrap(name, original))
        _watch_locators(self)

    def detach(self) -> None:
        """Restore the original methods."""
        for name, had_own, original in self._patched:
            if had_own:
                setattr(self._page, name, original)
            else:
                delattr(self._page, name)
        self._patched.clear()
        _unwatch_locators(self)

    def owns(self, locator: Any) -> bool:
        try:
            return locator.page is self._page
        except Exception:
            return False

    def _wrap(self, name: str, original: Any) -> Any:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return self.run_action(name, original, args, kwargs, locator=None)

        wrapper.__name__ = name
        return wrapper

    # ------------------------------------------------------------------
    # Recording
    # ------------------------------------------------------------------

    def run_action(
        self, name: str, original: Any, args: tuple, kwargs: dict, locator: Any
    ) -> Any:
        info = _parse_call(name, args, kwargs, _describe(locator) if locator else None)
        x = y = shot = None

        target = self._target(locator, info["selector"])
        # Inspect typed-into fields first: this also waits for them to appear.
        if info["text"] is not None and name in _TEXT_ENTRY:
            info["text"] = self._session.protect(info["text"], self._is_sensitive(target))
        if _is_typed_character(name, info) and self._is_sensitive(target):
            info["key"] = self._session.protect(info["key"], True)
        if target is not None and name in _WITH_CURSOR:
            x, y = self._locate(target)
        if name in _BEFORE_SHOT:
            shot = self.screenshot()

        try:
            result = original(*args, **kwargs)
        except Exception as exc:
            self._log(name, info, x, y, shot or self.screenshot(), error=str(exc))
            raise

        if name not in _BEFORE_SHOT:
            shot = self.screenshot()
        self._log(name, info, x, y, shot)
        return result

    def _target(self, locator: Any, selector: Optional[str]) -> Any:
        if locator is not None:
            return locator.first
        if selector:
            try:
                return self._page.locator(selector).first
            except Exception:
                return None
        return None

    def _locate(self, target: Any) -> Tuple[Optional[float], Optional[float]]:
        try:
            target.scroll_into_view_if_needed(timeout=_LOCATE_TIMEOUT_MS)
            return _center(target.bounding_box(timeout=_LOCATE_TIMEOUT_MS))
        except Exception:
            return None, None

    def _is_sensitive(self, target: Any) -> bool:
        try:
            return bool(target.evaluate(_IS_SENSITIVE_JS, timeout=_INSPECT_TIMEOUT_MS))
        except Exception:
            return True  # Cannot inspect the field: do not store what was typed.

    def screenshot(self) -> Optional[bytes]:
        """Capture the viewport as PNG bytes. Returns None on failure."""
        if self._page.is_closed():
            return None
        try:
            return self._page.screenshot(type="png", full_page=False)
        except Exception:
            try:  # Usually a navigation in flight: let it settle and retry once.
                self._page.wait_for_load_state("load", timeout=5000)
                return self._page.screenshot(type="png", full_page=False)
            except Exception as exc:
                _warn(f"screenshot failed: {str(exc).splitlines()[0]}")
                return None

    def _log(
        self,
        name: str,
        info: dict,
        x: Optional[float],
        y: Optional[float],
        shot: Optional[bytes],
        error: Optional[str] = None,
    ) -> None:
        try:
            self._session.log_action(
                action_name=name,
                screenshot=shot,
                cursor_x=x,
                cursor_y=y,
                step_type=_STEP_TYPES.get(name, StepType.custom),
                metadata={"error": self._session.scrub(error)} if error else None,
                thought=f"{name} failed" if error else None,
                **info,
            )
        except Exception as exc:  # Never let logging errors crash the agent.
            _warn(f"failed to log step '{name}': {exc}")


class AsyncPlaywrightHook(PlaywrightHook):
    """Same as PlaywrightHook, for pages from playwright.async_api."""

    async def run_action(
        self, name: str, original: Any, args: tuple, kwargs: dict, locator: Any
    ) -> Any:
        info = _parse_call(name, args, kwargs, _describe(locator) if locator else None)
        x = y = shot = None

        target = self._target(locator, info["selector"])
        if info["text"] is not None and name in _TEXT_ENTRY:
            sensitive = await self._is_sensitive(target)
            info["text"] = self._session.protect(info["text"], sensitive)
        if _is_typed_character(name, info) and await self._is_sensitive(target):
            info["key"] = self._session.protect(info["key"], True)
        if target is not None and name in _WITH_CURSOR:
            x, y = await self._locate(target)
        if name in _BEFORE_SHOT:
            shot = await self.screenshot()

        try:
            result = await original(*args, **kwargs)
        except Exception as exc:
            self._log(name, info, x, y, shot or await self.screenshot(), error=str(exc))
            raise

        if name not in _BEFORE_SHOT:
            shot = await self.screenshot()
        self._log(name, info, x, y, shot)
        return result

    def _wrap(self, name: str, original: Any) -> Any:
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            return await self.run_action(name, original, args, kwargs, locator=None)

        wrapper.__name__ = name
        return wrapper

    async def _locate(self, target: Any) -> Tuple[Optional[float], Optional[float]]:
        try:
            await target.scroll_into_view_if_needed(timeout=_LOCATE_TIMEOUT_MS)
            return _center(await target.bounding_box(timeout=_LOCATE_TIMEOUT_MS))
        except Exception:
            return None, None

    async def _is_sensitive(self, target: Any) -> bool:
        try:
            return bool(await target.evaluate(_IS_SENSITIVE_JS, timeout=_INSPECT_TIMEOUT_MS))
        except Exception:
            return True

    async def screenshot(self) -> Optional[bytes]:
        if self._page.is_closed():
            return None
        try:
            return await self._page.screenshot(type="png", full_page=False)
        except Exception:
            try:
                await self._page.wait_for_load_state("load", timeout=5000)
                return await self._page.screenshot(type="png", full_page=False)
            except Exception as exc:
                _warn(f"screenshot failed: {str(exc).splitlines()[0]}")
                return None


# ---------------------------------------------------------------------------
# Locator patching
#
# Locators are created on the fly, so their methods are patched on the class,
# once, while at least one session is recording.
# ---------------------------------------------------------------------------

_watchers: Dict[type, List[PlaywrightHook]] = {}
_locator_originals: Dict[type, Dict[str, Any]] = {}


def _locator_class(hook: PlaywrightHook) -> Optional[type]:
    try:
        return type(hook._page.locator("html"))
    except Exception:
        return None


def _find_hook(cls: type, locator: Any) -> Optional[PlaywrightHook]:
    for hook in reversed(_watchers.get(cls, [])):
        if hook.owns(locator):
            return hook
    return None


def _wrap_locator_method(cls: type, name: str, original: Any) -> Any:
    if inspect.iscoroutinefunction(original):
        async def async_wrapper(locator: Any, *args: Any, **kwargs: Any) -> Any:
            bound = original.__get__(locator, cls)
            hook = _find_hook(cls, locator)
            if hook is None:
                return await bound(*args, **kwargs)
            return await hook.run_action(name, bound, args, kwargs, locator=locator)

        return async_wrapper

    def wrapper(locator: Any, *args: Any, **kwargs: Any) -> Any:
        bound = original.__get__(locator, cls)
        hook = _find_hook(cls, locator)
        if hook is None:
            return bound(*args, **kwargs)
        return hook.run_action(name, bound, args, kwargs, locator=locator)

    return wrapper


def _watch_locators(hook: PlaywrightHook) -> None:
    cls = _locator_class(hook)
    if cls is None:
        return
    if cls not in _locator_originals:
        originals = {n: cls.__dict__[n] for n in _LOCATOR_METHODS if n in cls.__dict__}
        _locator_originals[cls] = originals
        for name, original in originals.items():
            setattr(cls, name, _wrap_locator_method(cls, name, original))
    _watchers.setdefault(cls, []).append(hook)


def _unwatch_locators(hook: PlaywrightHook) -> None:
    for cls, hooks in list(_watchers.items()):
        if hook in hooks:
            hooks.remove(hook)
        if not hooks:
            for name, original in _locator_originals.pop(cls, {}).items():
                setattr(cls, name, original)
            del _watchers[cls]
