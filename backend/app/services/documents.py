from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models import DiscountType, Document, DocumentStatus, LineItem, User
from app.schemas import DocumentCreate, DocumentUpdate, LineItemIn
from app.services.calculations import (
    CalculationError,
    DiscountType as CalcDiscountType,
    LineInput,
    compute_document,
    money_to_cents,
)


FINALIZED_MSG = "Document is finalized and cannot be edited"


def _to_line_input(line: LineItemIn) -> LineInput:
    discount_type = CalcDiscountType(line.discount_type)
    discount_value = Decimal(line.discount_value or "0")
    tax = Decimal(line.tax_percent) if line.tax_percent is not None else None
    return LineInput(
        description=line.description,
        quantity=line.quantity,
        unit_price_cents=money_to_cents(line.unit_price),
        discount_type=discount_type,
        discount_value=discount_value,
        tax_percent=tax,
    )


def _apply_totals(doc: Document, line_models: list[LineItem], inputs: list[LineItemIn]) -> None:
    try:
        totals = compute_document([_to_line_input(li) for li in inputs])
    except CalculationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    for model, result in zip(line_models, totals.lines, strict=True):
        model.subtotal_cents = result.subtotal_cents
        model.discount_amount_cents = result.discount_amount_cents
        model.tax_amount_cents = result.tax_amount_cents
        model.line_total_cents = result.line_total_cents

    doc.subtotal_cents = totals.subtotal_cents
    doc.total_discount_cents = totals.total_discount_cents
    doc.total_tax_cents = totals.total_tax_cents
    doc.grand_total_cents = totals.grand_total_cents


def _build_line_models(doc: Document, lines: list[LineItemIn]) -> list[LineItem]:
    models: list[LineItem] = []
    for line in lines:
        models.append(
            LineItem(
                document=doc,
                description=line.description,
                quantity=line.quantity,
                unit_price_cents=money_to_cents(line.unit_price),
                discount_type=DiscountType(line.discount_type),
                discount_value=Decimal(line.discount_value or "0"),
                tax_percent=Decimal(line.tax_percent) if line.tax_percent is not None else None,
            )
        )
    return models


def _require_draft(doc: Document) -> None:
    if doc.status == DocumentStatus.finalized:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=FINALIZED_MSG)


def get_owned_document(db: Session, user: User, document_id: int) -> Document:
    doc = (
        db.query(Document)
        .options(joinedload(Document.lines))
        .filter(Document.id == document_id, Document.user_id == user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return doc


def list_documents(db: Session, user: User) -> list[Document]:
    return (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.issue_date.desc(), Document.id.desc())
        .all()
    )


def create_document(db: Session, user: User, payload: DocumentCreate) -> Document:
    doc = Document(
        user_id=user.id,
        title=payload.title.strip(),
        customer=payload.customer.strip(),
        issue_date=payload.issue_date,
        status=DocumentStatus.draft,
    )
    db.add(doc)
    db.flush()
    line_models = _build_line_models(doc, payload.lines)
    for lm in line_models:
        db.add(lm)
    _apply_totals(doc, line_models, payload.lines)
    db.commit()
    return get_owned_document(db, user, doc.id)


def update_document(db: Session, user: User, document_id: int, payload: DocumentUpdate) -> Document:
    doc = get_owned_document(db, user, document_id)
    _require_draft(doc)

    if payload.title is not None:
        doc.title = payload.title.strip()
    if payload.customer is not None:
        doc.customer = payload.customer.strip()
    if payload.issue_date is not None:
        doc.issue_date = payload.issue_date

    if payload.lines is not None:
        doc.lines.clear()
        db.flush()
        line_models = _build_line_models(doc, payload.lines)
        for lm in line_models:
            db.add(lm)
        _apply_totals(doc, line_models, payload.lines)
    else:
        # Recompute from existing lines if metadata-only update
        inputs = [_line_model_to_in(l) for l in doc.lines]
        _apply_totals(doc, list(doc.lines), inputs)

    db.commit()
    return get_owned_document(db, user, doc.id)


def _line_model_to_in(line: LineItem) -> LineItemIn:
    from app.services.calculations import cents_to_money

    discount_value = None
    if line.discount_type != DiscountType.none:
        if line.discount_type == DiscountType.fixed:
            discount_value = cents_to_money(money_to_cents(line.discount_value))
        else:
            discount_value = str(line.discount_value)
    tax = str(line.tax_percent) if line.tax_percent is not None else None
    return LineItemIn(
        description=line.description,
        quantity=line.quantity,
        unit_price=cents_to_money(line.unit_price_cents),
        discount_type=line.discount_type.value,
        discount_value=discount_value,
        tax_percent=tax,
    )


def delete_document(db: Session, user: User, document_id: int) -> None:
    doc = get_owned_document(db, user, document_id)
    _require_draft(doc)
    db.delete(doc)
    db.commit()


def validate_for_finalize(doc: Document) -> None:
    errors: list[str] = []
    if not doc.title.strip():
        errors.append("Title is required")
    if not doc.customer.strip():
        errors.append("Customer is required")
    if not doc.lines:
        errors.append("Document must have at least one line item")
    for idx, line in enumerate(doc.lines, start=1):
        if line.quantity < 1:
            errors.append(f"Line {idx}: Quantity must be at least 1")
        if line.unit_price_cents < 0:
            errors.append(f"Line {idx}: Unit price must be >= 0")
        if not line.description.strip():
            errors.append(f"Line {idx}: Description is required")
    if errors:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=errors)


def finalize_document(db: Session, user: User, document_id: int) -> Document:
    doc = get_owned_document(db, user, document_id)
    _require_draft(doc)
    validate_for_finalize(doc)
    # Recompute once more before locking
    inputs = [_line_model_to_in(l) for l in doc.lines]
    _apply_totals(doc, list(doc.lines), inputs)
    doc.status = DocumentStatus.finalized
    db.commit()
    return get_owned_document(db, user, doc.id)


def duplicate_document(db: Session, user: User, document_id: int) -> Document:
    source = get_owned_document(db, user, document_id)
    payload = DocumentCreate(
        title=f"{source.title} (copy)",
        customer=source.customer,
        issue_date=date.today(),
        lines=[_line_model_to_in(l) for l in source.lines],
    )
    return create_document(db, user, payload)


def summary_report(db: Session, user: User, from_date: date, to_date: date) -> dict:
    if to_date < from_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'to' date must be on or after 'from' date",
        )
    docs = (
        db.query(Document)
        .filter(
            Document.user_id == user.id,
            Document.status == DocumentStatus.finalized,
            Document.issue_date >= from_date,
            Document.issue_date <= to_date,
        )
        .all()
    )
    return {
        "document_count": len(docs),
        "sum_grand_total_cents": sum(d.grand_total_cents for d in docs),
        "sum_total_tax_cents": sum(d.total_tax_cents for d in docs),
        "sum_total_discount_cents": sum(d.total_discount_cents for d in docs),
        "from_date": from_date,
        "to_date": to_date,
    }
