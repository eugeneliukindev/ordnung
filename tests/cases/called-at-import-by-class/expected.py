class First:
    pass


def default():
    return 1


class Second:
    value = default()


class Third:
    pass


def load():
    return First()
