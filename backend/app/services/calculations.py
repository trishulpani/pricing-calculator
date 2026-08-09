"""Pure money calculation helpers — no DB or HTTP dependencies.

Money is represented in integer cents. Rounding uses half-up to the nearest cent
for percent-derived amounts (discount and tax).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Sequence


class DiscountType(str, Enum):
    NONE = "none"
    PERCENT = "percent"
    FIXED = "fixed"


class CalculationError(ValueError):
    """Raised when line inputs violate business rules."""


def round_half_up_cents(value: Decimal) -> int:
    """Round a Decimal amount (in cents, possibly fractional) to nearest int cent."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def money_to_cents(amount: str | Decimal | int | float) -> int:
    """Convert a decimal money string/number to integer cents (half-up)."""
    d = Decimal(str(amount))
    return int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def cents_to_money(cents: int) -> str:
    """Format integer cents as a two-decimal money string."""
    sign = "-" if cents < 0 else ""
    abs_cents = abs(cents)
    return f"{sign}{abs_cents // 100}.{abs_cents % 100:02d}"


@dataclass(frozen=True)
class LineInput:
    description: str
    quantity: int
    unit_price_cents: int
    discount_type: DiscountType = DiscountType.NONE
    discount_value: Decimal = Decimal("0")  # percent (0-100) or fixed dollars as Decimal
    tax_percent: Decimal | None = None


@dataclass(frozen=True)
class LineResult:
    description: str
    quantity: int
    unit_price_cents: int
    subtotal_cents: int
    discount_amount_cents: int
    after_discount_cents: int
    tax_amount_cents: int
    line_total_cents: int
    discount_type: DiscountType
    discount_value: Decimal
    tax_percent: Decimal | None


@dataclass(frozen=True)
class DocumentTotals:
    subtotal_cents: int
    total_discount_cents: int
    total_tax_cents: int
    grand_total_cents: int
    lines: tuple[LineResult, ...]


def compute_line(line: LineInput) -> LineResult:
    if line.quantity < 1:
        raise CalculationError("Quantity must be at least 1")
    if line.unit_price_cents < 0:
        raise CalculationError("Unit price must be >= 0")

    subtotal = line.quantity * line.unit_price_cents

    if line.discount_type == DiscountType.NONE:
        discount_amount = 0
    elif line.discount_type == DiscountType.PERCENT:
        if line.discount_value < 0 or line.discount_value > 100:
            raise CalculationError("Discount percent must be between 0 and 100")
        discount_amount = round_half_up_cents(
            Decimal(subtotal) * Decimal(line.discount_value) / Decimal("100")
        )
    elif line.discount_type == DiscountType.FIXED:
        # discount_value is dollars; convert to cents
        fixed_cents = money_to_cents(line.discount_value)
        if fixed_cents < 0:
            raise CalculationError("Fixed discount must be >= 0")
        if fixed_cents > subtotal:
            raise CalculationError("Fixed discount cannot exceed line subtotal")
        discount_amount = fixed_cents
    else:
        raise CalculationError("Provide either percent or fixed discount, not both")

    after_discount = subtotal - discount_amount

    if line.tax_percent is None:
        tax_amount = 0
        tax_percent: Decimal | None = None
    else:
        if line.tax_percent < 0:
            raise CalculationError("Tax percent must be >= 0")
        tax_percent = Decimal(line.tax_percent)
        tax_amount = round_half_up_cents(
            Decimal(after_discount) * tax_percent / Decimal("100")
        )

    return LineResult(
        description=line.description,
        quantity=line.quantity,
        unit_price_cents=line.unit_price_cents,
        subtotal_cents=subtotal,
        discount_amount_cents=discount_amount,
        after_discount_cents=after_discount,
        tax_amount_cents=tax_amount,
        line_total_cents=after_discount + tax_amount,
        discount_type=line.discount_type,
        discount_value=Decimal(line.discount_value),
        tax_percent=tax_percent,
    )


def compute_document(lines: Sequence[LineInput]) -> DocumentTotals:
    results = tuple(compute_line(line) for line in lines)
    return DocumentTotals(
        subtotal_cents=sum(r.subtotal_cents for r in results),
        total_discount_cents=sum(r.discount_amount_cents for r in results),
        total_tax_cents=sum(r.tax_amount_cents for r in results),
        grand_total_cents=sum(r.line_total_cents for r in results),
        lines=results,
    )
