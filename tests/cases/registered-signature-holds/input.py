class Filters:
    pass


@app.get("/users")
def users(filters: Filters):
    pass
