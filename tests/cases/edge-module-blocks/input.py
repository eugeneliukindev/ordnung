def run():
    return json


try:
    import json
except ImportError:
    json = None
    # the end of the fallback


LIMIT = 1


try:
    import yaml
finally:
    pass
    # the end of the finally


match LIMIT:
    case 1:
        pass
    # the end of the match
