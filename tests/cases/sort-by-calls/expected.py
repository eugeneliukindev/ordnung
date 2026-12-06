def load(path):
    return _parse(_read(path))


def _parse(text):
    return text.split()


def _read(path):
    return _open(path).read()


def _open(path):
    return path.open()


def save(path, items):
    _open(path).write(" ".join(items))


def ping(count):
    return pong(count - 1) if count else 0


def pong(count):
    return ping(count - 1) if count else 1


class Store:
    def items(self):
        return self._load_all()

    def _load_all(self):
        self._check()
        return []

    def _check(self):
        pass

    def clear(self):
        self._check()
