"""The compressors."""

from __future__ import annotations

import zlib
from abc import ABC

__all__ = ["Compressor"]


class Compressor(ABC):
    pass
