import flask


@flask.Blueprint("shop", __name__).route("/shop")
def shop():
    return "shop"


def helper():
    return 1


app = flask.Flask(__name__)


@app.route("/")
def index():
    return str(helper())
