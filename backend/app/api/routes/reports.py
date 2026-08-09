from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import ReportSummaryOut
from app.services import documents as doc_service
from app.services.calculations import cents_to_money

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/summary", response_model=ReportSummaryOut)
def summary_report(
    from_date: date = Query(..., alias="from"),
    to_date: date = Query(..., alias="to"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = doc_service.summary_report(db, user, from_date, to_date)
    return ReportSummaryOut(
        document_count=data["document_count"],
        sum_grand_total=cents_to_money(data["sum_grand_total_cents"]),
        sum_total_tax=cents_to_money(data["sum_total_tax_cents"]),
        sum_total_discount=cents_to_money(data["sum_total_discount_cents"]),
        from_date=data["from_date"],
        to_date=data["to_date"],
    )
