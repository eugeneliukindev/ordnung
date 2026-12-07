import json

try:
    import msgspec
except ModuleNotFoundError as error:
    raise ImportError("msgspec is needed") from error

__all__ = ["load"]


class _Cache:
    pass


def _parse(text):
    return json.loads(text)


def load(text):
    return _Cache(), _parse(text), msgspec
