def load():
    return First()


def default():
    return 1


class First:
    pass


class Second:
    value = default()


class Third:
    pass
