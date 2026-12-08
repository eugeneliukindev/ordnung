"""The formatters a file ordnung changed goes through: ruff and black, each run as a process."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, assert_never

if TYPE_CHECKING:
    from pathlib import Path


class FormatterNotFoundError(Exception):
    """The formatter the settings ask for is installed nowhere ordnung looks."""

    def __init__(self, *, formatter: FormatterName) -> None:
        """Take the name of the formatter."""
        super().__init__(
            f"formatter = {formatter}, but no {formatter} was found: "
            f"install ordnung[{formatter}], or put {formatter} on the PATH",
        )

        self.formatter = formatter


class FormatterError(Exception):
    """A formatter failed on a file: the file is left as it was."""

    def __init__(self, *, formatter: FormatterName, reason: str) -> None:
        """Take the name of the formatter and what it said."""
        super().__init__(f"{formatter} failed: {reason}")

        self.formatter = formatter
        self.reason = reason


class FormatterName(StrEnum):
    """The formatter a file goes through once ordnung changed it."""

    NONE = "none"
    RUFF = "ruff"
    BLACK = "black"


@dataclass(frozen=True, slots=True)
class Formatter:
    """A formatter run as a process: the code on its stdin, the code formatted on its stdout.

    The path of the file tells the formatter which config of its own to read, and what it excludes.
    """

    name: FormatterName
    # all but the path and the `-` of stdin
    command: tuple[str, ...]

    def format(self, source: bytes, path: Path) -> bytes:
        """The source as the formatter writes it.

        Raises `FormatterError` when the formatter fails, or gives nothing back for a file that is not empty.
        """
        completed = subprocess.run(  # noqa: S603 - the formatter the user asked for, on a file of the user
            [*self.command, "--stdin-filename", str(path), "-"],
            input=source,
            capture_output=True,
            check=False,
        )

        reason = completed.stderr.decode(errors="replace").strip()
        if completed.returncode != 0:
            raise FormatterError(formatter=self.name, reason=reason or f"exit code {completed.returncode}")
        # written as it is, the file would be lost
        if source.strip() and not completed.stdout.strip():
            raise FormatterError(formatter=self.name, reason="it gave nothing back")

        return completed.stdout


def find_formatter(name: FormatterName) -> Formatter | None:
    """The formatter of a name, `None` for `none`.

    Raises `FormatterNotFoundError` when it is installed nowhere ordnung looks.
    """
    match name:
        case FormatterName.NONE:
            return None
        case FormatterName.RUFF:
            # ruff applies its `exclude` to a file read from stdin only when told to
            return Formatter(name, (_ruff(), "format", "--force-exclude"))
        case FormatterName.BLACK:
            # black applies the `force-exclude` of its config to stdin by itself, and takes no flag for it
            return Formatter(name, (*_black(), "--quiet"))
        case _:  # pragma: no cover  # a case for each name above
            assert_never(name)


def _ruff() -> str:
    """The binary of ruff: of the package installed beside ordnung, else the one on the PATH."""
    name = FormatterName.RUFF

    if importlib.util.find_spec(name) is not None:
        # public from ruff 0.16
        find = getattr(importlib.import_module(name), "find_ruff_bin", None)
        if find is not None:
            return str(find())
    return _on_path(name)


def _black() -> tuple[str, ...]:
    """How to run black: as a module of the Python of ordnung when installed beside it, else from the PATH."""
    name = FormatterName.BLACK

    if importlib.util.find_spec(name) is not None:
        return (sys.executable, "-m", name)
    return (_on_path(name),)


def _on_path(name: FormatterName) -> str:
    """The binary of a formatter on the PATH; raises `FormatterNotFoundError` when there is none."""
    found = shutil.which(name)
    if found is None:
        raise FormatterNotFoundError(formatter=name)
    return found
