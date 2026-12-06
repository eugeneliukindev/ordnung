from __future__ import annotations

from dataclasses import dataclass


class Address:
    pass


@dataclass
class User:
    address: Address
