"""Reorder copies of installed libraries with each preset, and fail on what that breaks.

For each library and preset: a second run must change nothing, ordnung must not crash, and every module that imports
before the reorder must import after it. `nox -s corpus` installs the libraries and runs this.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PRESETS = ("ordnung", "minimal", "cce")
# a module of each library that imports, imports again after the reorder: each walked from the top
_IMPORT_ALL = """
import importlib, json, pkgutil, sys
top = importlib.import_module(sys.argv[1])
names = [sys.argv[1], *(info.name for info in pkgutil.walk_packages(getattr(top, "__path__", []), sys.argv[1] + "."))]
imported = []
for name in names:
    if name.rpartition(".")[2] == "__main__":
        continue
    try:
        importlib.import_module(name)
    except BaseException:
        continue
    imported.append(name)
print(json.dumps(imported))
"""


def main(libraries: list[str]) -> int:
    """Reorder each library with each preset; the exit code is the count of the runs that broke something."""
    broken = 0
    with tempfile.TemporaryDirectory() as temporary:
        for library in libraries:
            source = _source_of(library)
            before = set(_imported(library, path=None))
            for preset in PRESETS:
                copy = Path(temporary) / preset / library
                shutil.copytree(source.parent, copy, ignore=shutil.ignore_patterns("__pycache__"))
                problems = _problems(library, copy, preset=preset, before=before)
                sys.stdout.write(f"{library:12} {preset:8} {'; '.join(problems) or 'ok'}\n")
                broken += bool(problems)
    return broken


def _problems(library: str, copy: Path, *, preset: str, before: set[str]) -> list[str]:
    config = copy / "ordnung.toml"
    config.write_text(f'preset = "{preset}"\nexclude = []\nrespect-gitignore = false\n', encoding="utf-8")
    first = _ordnung("format", "--config", str(config), str(copy))
    second = _ordnung("format", "--check", "--config", str(config), str(copy))

    problems = [f"ordnung exited with {first.returncode}: {first.stderr.strip()[-200:]}"] if first.returncode else []
    if second.returncode:
        problems.append("a second run changes the code")
    lost = before - set(_imported(library, path=copy))
    if lost:
        problems.append(f"no longer import: {', '.join(sorted(lost))}")
    return problems


def _source_of(library: str) -> Path:
    """The `__init__.py` of an installed package; its directory is what is copied."""
    spec = importlib.util.find_spec(library)
    if spec is None or spec.origin is None or not spec.submodule_search_locations:
        message = f"{library} is no installed package"
        raise SystemExit(message)
    return Path(spec.origin)


def _imported(library: str, *, path: Path | None) -> list[str]:
    """The modules of a library that import: as installed, or from the copy at `path`."""
    environment = None if path is None else {**os.environ, "PYTHONPATH": str(path.parent)}
    run = subprocess.run(  # noqa: S603 - the Python of this run, on a script of this file
        [sys.executable, "-c", _IMPORT_ALL, library],
        capture_output=True,
        text=True,
        env=environment,
        check=True,
    )
    imported: list[str] = json.loads(run.stdout.splitlines()[-1])
    return imported


def _ordnung(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - ordnung of this run
        [sys.executable, "-m", "ordnung", *arguments, "--no-cache", "--quiet"],
        capture_output=True,
        text=True,
        check=False,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
