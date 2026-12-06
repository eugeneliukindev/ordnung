import pytest


class TestUser:
    def test_save(self):
        pass

    async def on_saved(self):
        pass

    def test_load(self):
        pass

    @pytest.fixture
    def test_user(self):
        return "fixture named like a test"

    @property
    def _cache(self):
        return {}

    objects = UserManager()

    def on_loaded(self):
        pass

    def setup_method(self):
        pass

    class Meta(ModelBase):
        pass

    LIMIT = 1
