"""Calculator module — BEFORE state (stale documentation)."""


def add(a, b):
    """Add two numbers."""
    return a + b


def calculate_total(price, quantity):
    """Calculate the total price.

    Args:
        price: The unit price.
        quantity: The number of units.

    Returns:
        The total price.
    """
    return price * quantity


class Order:
    """Represents an order."""

    def apply_discount(self, amount):
        """Apply a discount to the order."""
        self.total -= amount
