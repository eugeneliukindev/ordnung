def pattern(level):
    return level * 2


class Lexer:
    def rule(level):
        return pattern(level)

    tokens = [rule(1), rule(2)]
