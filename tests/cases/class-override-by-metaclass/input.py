from myorm import ModelMeta


class User(metaclass=ModelMeta):
    def save(self):
        pass

    LIMIT = 10
    name = "user"


class Report:
    def save(self):
        pass

    LIMIT = 10
