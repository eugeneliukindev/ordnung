app = App()


@app.get("/users/{id}")
def user(id):
    pass


TIMEOUT = 1


@app.get("/users/me")
def me():
    pass
