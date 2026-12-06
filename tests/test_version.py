from importlib.metadata import version

import ordnung


def test_version_is_the_installed_one() -> None:
    installed = version("ordnung")

    assert ordnung.__version__ == installed
