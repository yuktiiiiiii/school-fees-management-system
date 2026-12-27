from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.student_charge import StudentCharge
from app.models.students import Student
from app.models.fee_head import FeeHead
from app.models.academic_period import AcademicPeriod
from app.schemas.student_charge import (
    StudentChargeCreate,
    StudentChargeResponse
)

router = APIRouter(
    prefix="/student-charges",
    tags=["Student Fee Charges"]
)


@router.post("/", response_model=StudentChargeResponse)
def create_student_charge(
    charge: StudentChargeCreate,
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(
        Student.id == charge.student_id,
        Student.is_active == True
    ).first()

    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    fee_head = db.query(FeeHead).filter(
        FeeHead.id == charge.fee_head_id,
        FeeHead.is_active == True
    ).first()

    if not fee_head:
        raise HTTPException(status_code=404, detail="Fee head not found")

    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == charge.academic_period_id
    ).first()

    if not period:
        raise HTTPException(status_code=404, detail="Academic period not found")

    new_charge = StudentCharge(**charge.model_dump())

    db.add(new_charge)
    db.commit()
    db.refresh(new_charge)

    return new_charge


@router.get("/", response_model=list[StudentChargeResponse])
def get_all_student_charges(db: Session = Depends(get_db)):
    return db.query(StudentCharge).all()


@router.get("/{charge_id}", response_model=StudentChargeResponse)
def get_student_charge(charge_id: int, db: Session = Depends(get_db)):
    charge = db.query(StudentCharge).filter(
        StudentCharge.id == charge_id
    ).first()

    if not charge:
        raise HTTPException(status_code=404, detail="Charge not found")

    return charge