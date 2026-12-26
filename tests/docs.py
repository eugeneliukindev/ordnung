from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def read_page(path: Path) -> str:
    """Keep plain example fences independent of the copy button in the rendered manual."""
    return path.read_text().replace(" { .copy }\n", "\n")
