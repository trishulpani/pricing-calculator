"""Unit tests for the pure calculation module."""

from decimal import Decimal

import pytest

from app.services.calculations import (
    CalculationError,
    DiscountType,
    LineInput,
    cents_to_money,
    compute_document,
    compute_line,
    money_to_cents,
)


def sample_lines() -> list[LineInput]:
    """Assignment sample document."""
    return [
        LineInput(
            description="Widget A",
            quantity=2,
            unit_price_cents=10000,
            discount_type=DiscountType.PERCENT,
            discount_value=Decimal("10"),
            tax_percent=Decimal("5"),
        ),
        LineInput(
            description="Widget B",
            quantity=1,
            unit_price_cents=5000,
            discount_type=DiscountType.NONE,
            tax_percent=Decimal("5"),
        ),
        LineInput(
            description="Service fee",
            quantity=1,
            unit_price_cents=20000,
            discount_type=DiscountType.FIXED,
            discount_value=Decimal("20"),
            tax_percent=None,
        ),
    ]


def test_sample_document_totals():
    totals = compute_document(sample_lines())
    assert cents_to_money(totals.subtotal_cents) == "450.00"
    assert cents_to_money(totals.total_discount_cents) == "40.00"
    assert cents_to_money(totals.total_tax_cents) == "11.50"
    assert cents_to_money(totals.grand_total_cents) == "421.50"


def test_sample_per_line_results():
    totals = compute_document(sample_lines())
    a, b, c = totals.lines

    assert a.subtotal_cents == 20000
    assert a.discount_amount_cents == 2000
    assert a.after_discount_cents == 18000
    assert a.tax_amount_cents == 900
    assert a.line_total_cents == 18900

    assert b.subtotal_cents == 5000
    assert b.discount_amount_cents == 0
    assert b.after_discount_cents == 5000
    assert b.tax_amount_cents == 250
    assert b.line_total_cents == 5250

    assert c.subtotal_cents == 20000
    assert c.discount_amount_cents == 2000
    assert c.after_discount_cents == 18000
    assert c.tax_amount_cents == 0
    assert c.line_total_cents == 18000


def test_tax_applies_after_discount():
    line = compute_line(
        LineInput(
            description="Item",
            quantity=1,
            unit_price_cents=10000,
            discount_type=DiscountType.PERCENT,
            discount_value=Decimal("10"),
            tax_percent=Decimal("5"),
        )
    )
    # 5% of 90.00 = 4.50, not 5% of 100
    assert line.tax_amount_cents == 450
    assert line.line_total_cents == 9450


def test_fixed_discount_rejects_over_subtotal():
    with pytest.raises(CalculationError, match="Fixed discount cannot exceed line subtotal"):
        compute_line(
            LineInput(
                description="Item",
                quantity=1,
                unit_price_cents=1000,
                discount_type=DiscountType.FIXED,
                discount_value=Decimal("20.00"),
            )
        )


def test_percent_discount_bounds():
    with pytest.raises(CalculationError, match="Discount percent must be between 0 and 100"):
        compute_line(
            LineInput(
                description="Item",
                quantity=1,
                unit_price_cents=1000,
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("150"),
            )
        )


def test_quantity_must_be_at_least_one():
    with pytest.raises(CalculationError, match="Quantity must be at least 1"):
        compute_line(
            LineInput(
                description="Item",
                quantity=0,
                unit_price_cents=1000,
            )
        )


def test_negative_unit_price_rejected():
    with pytest.raises(CalculationError, match="Unit price must be >= 0"):
        compute_line(
            LineInput(
                description="Item",
                quantity=1,
                unit_price_cents=-1,
            )
        )


def test_negative_tax_rejected():
    with pytest.raises(CalculationError, match="Tax percent must be >= 0"):
        compute_line(
            LineInput(
                description="Item",
                quantity=1,
                unit_price_cents=1000,
                tax_percent=Decimal("-1"),
            )
        )


def test_rounding_half_up():
    # 1 * 100 cents, 33.335% discount → 33.335 cents → rounds to 33
    line = compute_line(
        LineInput(
            description="Round",
            quantity=1,
            unit_price_cents=100,
            discount_type=DiscountType.PERCENT,
            discount_value=Decimal("33.335"),
        )
    )
    assert line.discount_amount_cents == 33


def test_money_helpers():
    assert money_to_cents("100.00") == 10000
    assert money_to_cents("11.50") == 1150
    assert cents_to_money(42150) == "421.50"
    assert cents_to_money(0) == "0.00"


def test_empty_document():
    totals = compute_document([])
    assert totals.subtotal_cents == 0
    assert totals.grand_total_cents == 0
