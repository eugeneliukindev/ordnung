from unittest import TestCase


class OrderCase(TestCase):
    def test_total(self):
        self.assertEqual(self.price * self.quantity, 12)

    def setUp(self):
        self.price = 4
        self.quantity = 3
