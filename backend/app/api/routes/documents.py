from datetime import date

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import (
    DocumentCreate,
    DocumentOut,
    DocumentSummaryOut,
    DocumentUpdate,
    document_to_out,
    document_to_summary,
)
from app.services import documents as doc_service
from app.services.calculations import cents_to_money

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=list[DocumentSummaryOut])
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [document_to_summary(d) for d in doc_service.list_documents(db, user)]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def create_document(
    payload: DocumentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return document_to_out(doc_service.create_document(db, user, payload))


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return document_to_out(doc_service.get_owned_document(db, user, document_id))


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: int,
    payload: DocumentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return document_to_out(doc_service.update_document(db, user, document_id, payload))


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc_service.delete_document(db, user, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/finalize", response_model=DocumentOut)
def finalize_document(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return document_to_out(doc_service.finalize_document(db, user, document_id))


@router.post("/{document_id}/duplicate", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def duplicate_document(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return document_to_out(doc_service.duplicate_document(db, user, document_id))


@router.get("/{document_id}/print", response_class=HTMLResponse)
def print_document(
    document_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = doc_service.get_owned_document(db, user, document_id)
    rows = "".join(
        f"""
        <tr>
          <td>{line.description}</td>
          <td class="num">{line.quantity}</td>
          <td class="num">{cents_to_money(line.unit_price_cents)}</td>
          <td class="num">{cents_to_money(line.discount_amount_cents)}</td>
          <td class="num">{cents_to_money(line.tax_amount_cents)}</td>
          <td class="num">{cents_to_money(line.line_total_cents)}</td>
        </tr>
        """
        for line in doc.lines
    )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{doc.title} — Print</title>
  <style>
    body {{ font-family: Georgia, 'Times New Roman', serif; margin: 2rem; color: #1a1a1a; }}
    h1 {{ margin-bottom: 0.25rem; }}
    .meta {{ color: #444; margin-bottom: 1.5rem; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 1rem; }}
    th, td {{ border-bottom: 1px solid #ccc; padding: 0.5rem; text-align: left; }}
    th.num, td.num {{ text-align: right; }}
    .totals {{ margin-top: 1.5rem; width: 280px; margin-left: auto; }}
    .totals div {{ display: flex; justify-content: space-between; padding: 0.25rem 0; }}
    .totals .grand {{ font-weight: bold; border-top: 2px solid #1a1a1a; margin-top: 0.5rem; padding-top: 0.5rem; }}
    @media print {{ .no-print {{ display: none; }} }}
  </style>
</head>
<body>
  <button class="no-print" onclick="window.print()">Print</button>
  <h1>{doc.title}</h1>
  <div class="meta">
    <div>Customer: {doc.customer}</div>
    <div>Issue date: {doc.issue_date.isoformat()}</div>
    <div>Status: {doc.status.value}</div>
  </div>
  <table>
    <thead>
      <tr>
        <th>Description</th>
        <th class="num">Qty</th>
        <th class="num">Unit price</th>
        <th class="num">Discount</th>
        <th class="num">Tax</th>
        <th class="num">Line total</th>
      </tr>
    </thead>
    <tbody>
      {rows}
    </tbody>
  </table>
  <div class="totals">
    <div><span>Subtotal</span><span>{cents_to_money(doc.subtotal_cents)}</span></div>
    <div><span>Total discount</span><span>{cents_to_money(doc.total_discount_cents)}</span></div>
    <div><span>Total tax</span><span>{cents_to_money(doc.total_tax_cents)}</span></div>
    <div class="grand"><span>Grand total</span><span>{cents_to_money(doc.grand_total_cents)}</span></div>
  </div>
</body>
</html>"""
    return HTMLResponse(content=html)
