import flask


app = flask.Flask(__name__)


def helper():
    return 1


@flask.Blueprint("shop", __name__).route("/shop")
def shop():
    return "shop"


@app.route("/")
def index():
    return str(helper())
