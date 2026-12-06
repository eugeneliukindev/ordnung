import importlib


class ImportError_(Exception):
    pass


__getattr__ = importlib.import_module(__name__).__dict__.get
