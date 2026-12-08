from myorm import ModelMeta


class User(metaclass=ModelMeta):
    def save(self):
        pass

    LIMIT = 10
    name = "user"


class Report:
    LIMIT = 10

    def save(self):
        pass
