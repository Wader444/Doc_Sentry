"""Calculator module — AFTER state (code changed, docs now stale)."""


def add(a, b):
    """Add two numbers."""
    return a + b


def calculate_total(price, quantity, tax=0.0) -> float:
    """Calculate the total price.

    Args:
        price: The unit price.
        quantity: The number of units.
        # STALE: 'tax' parameter not documented yet

    Returns:
        The total price.
        # STALE: return type changed to float
    """
    return price * quantity * (1 + tax)


class Order:
    """Represents an order."""

    def apply_discount(self, amount, reason="") -> bool:
        """Apply a discount to the order.
        # STALE: 'reason' parameter not documented, return type changed
        """
        self.total -= amount
        return True
