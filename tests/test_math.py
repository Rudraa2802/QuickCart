import pytest


def calculate_order_total(unit_price: float, quantity: int, tax_rate: float = 0.0) -> float:
    """Compute order total with optional tax rate."""
    if unit_price <= 0:
        raise ValueError("unit_price must be positive")
    if quantity <= 0:
        raise ValueError("quantity must be at least 1")
    subtotal = unit_price * quantity
    return round(subtotal * (1 + tax_rate), 2)


def test_basic_arithmetic_assertions() -> None:
    assert 2 + 2 == 4
    assert 10 - 3 == 7
    assert 5 * 4 == 20
    assert 15 / 3 == 5


def test_calculate_order_total_without_tax() -> None:
    total = calculate_order_total(unit_price=25.50, quantity=3)
    assert total == 76.50


def test_calculate_order_total_with_tax() -> None:
    total = calculate_order_total(unit_price=100.0, quantity=2, tax_rate=0.12)
    assert total == pytest.approx(224.0)


def test_calculate_order_total_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="unit_price"):
        calculate_order_total(unit_price=-10.0, quantity=1)

    with pytest.raises(ValueError, match="quantity"):
        calculate_order_total(unit_price=10.0, quantity=0)
