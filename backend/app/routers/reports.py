from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.booking import Booking
from app.models.event import CampusEvent
from app.models.listing import FoodListing
from app.models.report import IssueReport
from app.models.user import User
from app.schemas.campus import IssueReportCreate, IssueReportResponse


router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.post("", response_model=IssueReportResponse, status_code=status.HTTP_201_CREATED)
def create_report(
    report_data: IssueReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if report_data.related_listing_id is not None:
        if db.query(FoodListing.id).filter(
            FoodListing.id == report_data.related_listing_id
        ).first() is None:
            raise HTTPException(status_code=404, detail="Related listing not found")
    if report_data.related_booking_id is not None:
        if db.query(Booking.id).filter(
            Booking.id == report_data.related_booking_id
        ).first() is None:
            raise HTTPException(status_code=404, detail="Related booking not found")
    if report_data.related_user_id is not None:
        if db.query(User.id).filter(
            User.id == report_data.related_user_id
        ).first() is None:
            raise HTTPException(status_code=404, detail="Related user not found")
    if report_data.related_event_id is not None:
        if db.query(CampusEvent.id).filter(
            CampusEvent.id == report_data.related_event_id
        ).first() is None:
            raise HTTPException(status_code=404, detail="Related event not found")

    report = IssueReport(
        reported_by=current_user.id,
        status="pending",
        **report_data.model_dump(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
