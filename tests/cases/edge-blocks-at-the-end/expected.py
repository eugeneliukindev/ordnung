class Handler:

    # the first comment of the body

    LIMIT = 1

    def handle(self, value):
        try:
            return int(value)
        except ValueError:
            return None
        # the end of handle, as deep as its block

    def match(self, value):
        match value:
            case int():
                return value
            # the end of the last case
