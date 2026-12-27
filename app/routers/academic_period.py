from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.academic_period import AcademicPeriod
from app.schemas.academic_period import (
    AcademicPeriodCreate,
    AcademicPeriodResponse
)

router = APIRouter(
    prefix="/academic-periods",
    tags=["Academic Period Management"]
)

templates = Jinja2Templates(directory="app/templates")


@router.get("/manage", include_in_schema=False)
def academic_period_management_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="academic_period_management.html",
        context={}
    )


@router.post("/", response_model=AcademicPeriodResponse)
def create_academic_period(
    period: AcademicPeriodCreate,
    db: Session = Depends(get_db)
):
    new_period = AcademicPeriod(**period.model_dump())
    db.add(new_period)

    try:
        db.commit()
        db.refresh(new_period)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="This quarter already exists for the academic year"
        )

    return new_period


@router.get("/", response_model=list[AcademicPeriodResponse])
def get_all_academic_periods(db: Session = Depends(get_db)):
    return db.query(AcademicPeriod).order_by(
        AcademicPeriod.start_date
    ).all()


@router.get("/{period_id}", response_model=AcademicPeriodResponse)
def get_academic_period(
    period_id: int,
    db: Session = Depends(get_db)
):
    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == period_id
    ).first()

    if not period:
        raise HTTPException(
            status_code=404,
            detail="Academic period not found"
        )

    return period