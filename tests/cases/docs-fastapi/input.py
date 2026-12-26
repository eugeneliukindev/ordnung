from fastapi import APIRouter


router = APIRouter()


def total(price, quantity):
    return price * quantity


@router.get("/total")
def get_total(price: int, quantity: int):
    return total(price, quantity)
