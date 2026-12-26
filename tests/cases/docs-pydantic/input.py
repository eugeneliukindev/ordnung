from pydantic import BaseModel, field_validator


class Line(BaseModel):
    def total(self):
        return self.price * self.quantity

    price: int
    quantity: int

    @field_validator("quantity")
    @classmethod
    def positive(cls, value):
        if value < 1:
            raise ValueError("Invalid quantity")
        return value
