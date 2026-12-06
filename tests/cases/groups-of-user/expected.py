import pytest


class TestUser:
    class Meta(ModelBase):
        pass

    objects = UserManager()

    def setup_method(self):
        pass

    @pytest.fixture
    def test_user(self):
        return "fixture named like a test"

    def test_load(self):
        pass

    def test_save(self):
        pass

    @property
    def _cache(self):
        return {}

    async def on_saved(self):
        pass

    def on_loaded(self):
        pass

    LIMIT = 1
