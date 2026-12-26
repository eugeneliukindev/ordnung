from dataclasses import dataclass


@dataclass
class Order:
    currency = "USD"
    number: int
