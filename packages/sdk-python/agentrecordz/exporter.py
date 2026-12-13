"""
exporter.py — Writes trace bundles to disk in the user's local/internal system.

Output layout per run:
    .agentrecordz/
    └── runs/
        └── <run_id>/
            ├── trace.json        # Full TraceRun as JSON
            └── screenshots/
                ├── step_000.webp
                ├── step_001.webp
                └── ...
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

from agentrecordz.schema import TraceRun

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_OUTPUT_DIR = ".agentrecordz/runs"
WEBP_QUALITY = 72  # Keep file sizes small


# ---------------------------------------------------------------------------
# LocalExporter
# ---------------------------------------------------------------------------

class LocalExporter:
    """
    Manages the local file system output for a single TraceRun.

    Attributes:
        run (TraceRun): The trace being exported.
        run_dir (Path): The directory where this run's files are stored.
    """

    def __init__(self, run: TraceRun, output_dir: Optional[str] = None) -> None:
        self.run = run
        base = Path(output_dir or DEFAULT_OUTPUT_DIR)
        self.run_dir: Path = base / run.run_id
        self.screenshots_dir: Path = self.run_dir / "screenshots"

    def setup(self) -> None:
        """Create the output directories."""
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)

    def save_screenshot(self, raw_bytes: bytes, step_index: int) -> str:
        """
        Convert raw PNG bytes to WebP, save to disk, and return the
        relative filename (e.g. "screenshots/step_000.webp").
        """
        filename = f"step_{step_index:03d}.webp"
        output_path = self.screenshots_dir / filename

        try:
            from PIL import Image

            img = Image.open(io.BytesIO(raw_bytes))
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.save(output_path, format="WEBP", quality=WEBP_QUALITY, method=4)
        except ImportError:
            filename = f"step_{step_index:03d}.png"
            output_path = self.screenshots_dir / filename
            output_path.write_bytes(raw_bytes)
        except Exception:
            output_path.write_bytes(raw_bytes)

        return f"screenshots/{filename}"

    def finalize(self) -> None:
        """Write the final trace.json to disk."""
        trace_path = self.run_dir / "trace.json"
        trace_path.write_text(self.run.to_json(), encoding="utf-8")
