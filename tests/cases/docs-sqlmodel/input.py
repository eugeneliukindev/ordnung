from sqlmodel import Field, SQLModel


class Line(SQLModel, table=True):
    def total(self):
        return self.price * self.quantity

    id: int | None = Field(default=None, primary_key=True)
    price: int
    quantity: int
