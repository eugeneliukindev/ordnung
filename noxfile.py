"""The tests on each Python ordnung supports, with uv.lock, in an environment of its own under .nox.

Run every Python with ``nox -s tests``, or one with ``nox -s tests-3.12``; arguments after ``--`` go to pytest in place
of the paths of the tests. ``nox -s corpus`` reorders copies of some libraries with each preset and fails on what that
breaks. CI runs each as a job.
"""

from typing import Final

import nox

nox.needs_version = "==2026.10.20"
nox.options.default_venv_backend = "uv"
nox.options.error_on_missing_interpreters = True
nox.options.error_on_external_run = True

_PYTHONS: Final = nox.project.python_versions(nox.project.load_toml("pyproject.toml"))
# libraries of many kinds of code, each with wheels for the Python of the corpus
_CORPUS: Final = (
    "attrs",
    "click",
    "flask",
    "httpx",
    "jinja2",
    "pydantic",
    "requests",
    "rich",
    "sqlalchemy",
    "starlette",
)


@nox.session(python=_PYTHONS)
def tests(session: nox.Session) -> None:
    """Run the tests on a Python ordnung supports, with the locked versions."""
    # uv sync installs into .venv unless told the environment of the session
    session.run_install(
        "uv",
        "sync",
        "--locked",
        "--group",
        "test",
        env={"UV_PROJECT_ENVIRONMENT": session.virtualenv.location},
        external=True,
    )
    session.run("pytest", *session.posargs)


@nox.session(python="3.14")
def corpus(session: nox.Session) -> None:
    """Reorder copies of some libraries with each preset: a second run changes nothing, and every module still imports."""
    session.install(".", *_CORPUS)
    session.run("python", "tests/corpus.py", *_CORPUS)
