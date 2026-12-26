import tomllib
from importlib.metadata import version
from pathlib import Path

from ordnung import __version__


def test_version_is_the_installed_one() -> None:
    installed = version("ordnung")

    assert __version__ == installed


def test_documentation_header_tracks_package_version() -> None:
    config = Path(__file__).parent.parent / "zensical.toml"

    site_name = tomllib.loads(config.read_text())["project"]["site_name"]

    assert site_name == f"ordnung {__version__}"
