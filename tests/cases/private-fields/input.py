from dataclasses import dataclass


@dataclass(slots=True)
class Refresh:
    async def __call__(self):
        return self._issuer

    _issuer: str
    name: str
    _sessions: int


class Client:
    def _check(self):
        pass

    def run(self):
        pass

    _MAX = 3
    _count = 0
    _name: str

    @property
    def _active(self):
        return True

    @staticmethod
    def _make():
        return Client()
