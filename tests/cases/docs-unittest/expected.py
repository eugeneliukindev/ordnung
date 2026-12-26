from unittest import TestCase


class OrderCase(TestCase):
    def setUp(self):
        self.price = 4
        self.quantity = 3

    def test_total(self):
        self.assertEqual(self.price * self.quantity, 12)
