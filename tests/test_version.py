from importlib.metadata import version

from ordnung import __version__


def test_version_is_the_installed_one() -> None:
    installed = version("ordnung")

    assert __version__ == installed
