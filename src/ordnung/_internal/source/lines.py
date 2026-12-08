"""The lines of a module as written: each as bytes with its end, and the comment on it."""

from __future__ import annotations

import io
import tokenize
from dataclasses import dataclass


@dataclass(frozen=True, slots=True, kw_only=True)
class Comment:
    """A comment of a source: its line from 1, its column from 0 in bytes, and its text from its `#`."""

    line: int
    column: int
    text: str


class SourceLines:  # noqa: WPS214 - each question asked of the lines of a source, in one place
    """The lines of a source, numbered from 1, each with its end; and the comments `tokenize` finds on them.

    A line keeps its bytes as they are: its encoding, its indentation and its end, of Unix or of Windows.
    """

    __slots__ = ("_comments", "_lines", "comments", "newline")

    def __init__(self, source: bytes) -> None:
        """Take a source that `ast` parsed: `tokenize` reads it too."""
        self._lines = source.splitlines(keepends=True)
        ends = (_end(line) for line in self._lines)
        # of the first line that has one
        self.newline = next((end for end in ends if end), b"\n")
        self._comments: dict[int, Comment] = {}
        encoding = "utf-8"
        for token in tokenize.tokenize(io.BytesIO(source).readline):
            if token.type == tokenize.ENCODING:
                encoding = token.string
            elif token.type == tokenize.COMMENT:
                line, column = token.start
                # `tokenize` counts the characters of the line, the column of `ast` its bytes
                start = len(token.line[:column].encode(encoding))
                self._comments[line] = Comment(line=line, column=start, text=token.string)
        # each comment of the source, in the order of its lines
        self.comments = tuple(self._comments.values())

    def text(self, number: int) -> bytes:
        """A line as written, with its end."""
        return self._lines[number - 1]

    def comment(self, number: int) -> str | None:
        """The comment on a line, from its `#`; `None` for a line with none."""
        found = self._comments.get(number)
        return None if found is None else found.text

    def without(self, comment: Comment) -> bytes:
        """The source with one of its `comments` taken out of its line, as if it was never written."""
        lines = list(self._lines)
        line = lines[comment.line - 1]
        lines[comment.line - 1] = line[: comment.column].rstrip() + _end(line)
        return b"".join(lines)

    def is_blank(self, number: int) -> bool:
        """Whether a line holds nothing but whitespace."""
        return not self._lines[number - 1].strip()

    def is_between(self, number: int) -> bool:
        """Whether a line may stand between statements: blank, or a comment alone."""
        alone = number in self._comments and self._lines[number - 1].lstrip().startswith(b"#")
        return alone or self.is_blank(number)

    def indent(self, number: int) -> int:
        """How far a line is indented, in bytes of whitespace."""
        line = self._lines[number - 1]
        return len(line) - len(line.lstrip(b" \t\f"))

    def __len__(self) -> int:
        """How many lines there are."""
        return len(self._lines)


def _end(line: bytes) -> bytes:
    """The end of a line as written: of Unix, of Windows, or none for a last line with none."""
    return line[len(line.rstrip(b"\r\n")) :]
