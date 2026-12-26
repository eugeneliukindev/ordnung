from fastapi import APIRouter


router = APIRouter()


@router.get("/total")
def get_total(price: int, quantity: int):
    return total(price, quantity)


def total(price, quantity):
    return price * quantity
