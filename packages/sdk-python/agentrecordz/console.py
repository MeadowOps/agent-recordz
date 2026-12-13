"""console.py — Printing that cannot crash the host program."""

from __future__ import annotations

import sys
from typing import Optional, TextIO

_default_to_stderr = False


def use_stderr() -> None:
    """Keep stdout clean, for programs that speak a protocol over it."""
    global _default_to_stderr
    _default_to_stderr = True


def say(message: str = "", file: Optional[TextIO] = None) -> None:
    """
    print() that survives consoles which cannot encode every character
    (for example cp1252 on Windows, or an ASCII-only CI log).
    """
    stream = file or (sys.stderr if _default_to_stderr else sys.stdout)
    try:
        print(message, file=stream)
    except UnicodeEncodeError:
        encoding = getattr(stream, "encoding", None) or "ascii"
        print(message.encode(encoding, "replace").decode(encoding), file=stream)
