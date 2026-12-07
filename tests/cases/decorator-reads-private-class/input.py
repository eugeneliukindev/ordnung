def register(mode):
    return lambda function: function


class _Modes:
    FAST = 1


@register(_Modes.FAST)
def run():
    pass
