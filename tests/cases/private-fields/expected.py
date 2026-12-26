from dataclasses import dataclass


@dataclass(slots=True)
class Refresh:
    _issuer: str
    name: str
    _sessions: int

    async def __call__(self):
        return self._issuer


class Client:
    _MAX = 3
    _count = 0
    _name: str

    @staticmethod
    def _make():
        return Client()

    @property
    def _active(self):
        return True

    def run(self):
        pass

    def _check(self):
        pass
