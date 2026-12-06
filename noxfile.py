"""The tests on each Python ordnung supports, with uv.lock, in an environment of its own under .nox.

Run every Python with ``nox -s tests``, or one with ``nox -s tests-3.12``; arguments after ``--`` go to pytest in place
of the paths of the tests. CI runs each as a job.
"""

from typing import Final

import nox

nox.needs_version = "==2026.10.20"
nox.options.default_venv_backend = "uv"
nox.options.error_on_missing_interpreters = True
nox.options.error_on_external_run = True

_PYTHONS: Final = nox.project.python_versions(nox.project.load_toml("pyproject.toml"))


@nox.session(python=_PYTHONS)
def tests(session: nox.Session) -> None:
    """Run the tests on a Python ordnung supports, with the locked versions."""
    # the versions of uv.lock, into the environment of the session instead of .venv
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
