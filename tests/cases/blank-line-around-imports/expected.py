"""The compressors."""

from __future__ import annotations

__all__ = ["Compressor"]

import zlib
from abc import ABC


class Compressor(ABC):
    pass
