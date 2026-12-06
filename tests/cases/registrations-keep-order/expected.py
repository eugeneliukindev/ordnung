TIMEOUT = 1


app = App()


@app.get("/users/{id}")
def user(id):
    pass


@app.get("/users/me")
def me():
    pass
