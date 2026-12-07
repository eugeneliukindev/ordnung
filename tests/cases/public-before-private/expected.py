__all__ = ["load"]

import json

try:
    import msgspec
except ModuleNotFoundError as error:
    raise ImportError("msgspec is needed") from error


def load(text):
    return _Cache(), _parse(text), msgspec


class _Cache:
    pass


def _parse(text):
    return json.loads(text)
