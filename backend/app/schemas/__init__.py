from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.services.calculations import cents_to_money, money_to_cents


DiscountTypeLiteral = Literal["none", "percent", "fixed"]
DocumentStatusLiteral = Literal["draft", "finalized"]


class MoneyOut(BaseModel):
    """Helpers to serialize cents as money strings on responses."""


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: EmailStr

    model_config = {"from_attributes": True}


class LineItemIn(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    quantity: int
    unit_price: str  # decimal dollars
    discount_type: DiscountTypeLiteral = "none"
    discount_value: str | None = None  # percent or fixed dollars
    tax_percent: str | None = None

    @field_validator("quantity")
    @classmethod
    def quantity_at_least_one(cls, v: int) -> int:
        if v < 1:
            raise ValueError("Quantity must be at least 1")
        return v

    @field_validator("unit_price")
    @classmethod
    def unit_price_non_negative(cls, v: str) -> str:
        cents = money_to_cents(v)
        if cents < 0:
            raise ValueError("Unit price must be >= 0")
        return v

    @field_validator("tax_percent")
    @classmethod
    def tax_non_negative(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if Decimal(v) < 0:
            raise ValueError("Tax percent must be >= 0")
        return v

    @model_validator(mode="after")
    def validate_discount(self) -> "LineItemIn":
        if self.discount_type == "none":
            self.discount_value = None
            return self
        if self.discount_value is None or self.discount_value == "":
            raise ValueError("Discount value is required when discount_type is set")
        value = Decimal(self.discount_value)
        if self.discount_type == "percent":
            if value < 0 or value > 100:
                raise ValueError("Discount percent must be between 0 and 100")
        elif self.discount_type == "fixed":
            if value < 0:
                raise ValueError("Fixed discount must be >= 0")
        return self


class LineItemOut(BaseModel):
    id: int
    description: str
    quantity: int
    unit_price: str
    discount_type: DiscountTypeLiteral
    discount_value: str | None
    tax_percent: str | None
    subtotal: str
    discount_amount: str
    tax_amount: str
    line_total: str


class DocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    customer: str = Field(min_length=1, max_length=255)
    issue_date: date
    lines: list[LineItemIn] = Field(default_factory=list)


class DocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    customer: str | None = Field(default=None, min_length=1, max_length=255)
    issue_date: date | None = None
    lines: list[LineItemIn] | None = None


class DocumentSummaryOut(BaseModel):
    id: int
    title: str
    customer: str
    issue_date: date
    status: DocumentStatusLiteral
    subtotal: str
    total_discount: str
    total_tax: str
    grand_total: str


class DocumentOut(DocumentSummaryOut):
    lines: list[LineItemOut]


class ReportSummaryOut(BaseModel):
    document_count: int
    sum_grand_total: str
    sum_total_tax: str
    sum_total_discount: str
    from_date: date
    to_date: date


def _format_decimal(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def line_to_out(line) -> LineItemOut:
    discount_value = None
    if line.discount_type.value == "percent":
        discount_value = _format_decimal(Decimal(line.discount_value))
    elif line.discount_type.value == "fixed":
        discount_value = cents_to_money(money_to_cents(line.discount_value))
    tax = None
    if line.tax_percent is not None:
        tax = _format_decimal(Decimal(line.tax_percent))
    return LineItemOut(
        id=line.id,
        description=line.description,
        quantity=line.quantity,
        unit_price=cents_to_money(line.unit_price_cents),
        discount_type=line.discount_type.value,
        discount_value=discount_value,
        tax_percent=tax,
        subtotal=cents_to_money(line.subtotal_cents),
        discount_amount=cents_to_money(line.discount_amount_cents),
        tax_amount=cents_to_money(line.tax_amount_cents),
        line_total=cents_to_money(line.line_total_cents),
    )


def document_to_summary(doc) -> DocumentSummaryOut:
    return DocumentSummaryOut(
        id=doc.id,
        title=doc.title,
        customer=doc.customer,
        issue_date=doc.issue_date,
        status=doc.status.value,
        subtotal=cents_to_money(doc.subtotal_cents),
        total_discount=cents_to_money(doc.total_discount_cents),
        total_tax=cents_to_money(doc.total_tax_cents),
        grand_total=cents_to_money(doc.grand_total_cents),
    )


def document_to_out(doc) -> DocumentOut:
    summary = document_to_summary(doc)
    return DocumentOut(**summary.model_dump(), lines=[line_to_out(l) for l in doc.lines])
