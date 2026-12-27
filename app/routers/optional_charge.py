from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.student_charge import StudentCharge
from app.models.students import Student
from app.models.fee_head import FeeHead
from app.models.academic_period import AcademicPeriod
from app.models.user import User
from app.routers.auth import get_current_user
from app.schemas.optional_charge import (
    OptionalChargeCreate,
    OptionalChargeResponse
)

router = APIRouter(
    prefix="/optional-charges",
    tags=["Optional Charges"]
)


def get_staff(current_user: User = Depends(get_current_user)):
    if current_user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Staff access required"
        )

    return current_user


@router.post("/", response_model=list[OptionalChargeResponse])
def assign_optional_charge(
    charge_data: OptionalChargeCreate,
    db: Session = Depends(get_db),
    staff: User = Depends(get_staff)
):
    fee_head = db.query(FeeHead).filter(
        FeeHead.id == charge_data.fee_head_id,
        FeeHead.is_active == True
    ).first()

    if not fee_head:
        raise HTTPException(
            status_code=404,
            detail="Fee head not found"
        )

    if fee_head.is_recurring:
        raise HTTPException(
            status_code=400,
            detail="Optional charges must use a non-recurring fee head"
        )

    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == charge_data.academic_period_id
    ).first()

    if not period:
        raise HTTPException(
            status_code=404,
            detail="Academic period not found"
        )

    student_ids = list(set(charge_data.student_ids))

    students = db.query(Student).filter(
        Student.id.in_(student_ids),
        Student.is_active == True,
        Student.status == "Active"
    ).all()

    if len(students) != len(student_ids):
        raise HTTPException(
            status_code=400,
            detail="One or more students are invalid or inactive"
        )

    existing_charges = db.query(StudentCharge.student_id).filter(
        StudentCharge.student_id.in_(student_ids),
        StudentCharge.fee_head_id == charge_data.fee_head_id,
        StudentCharge.academic_period_id == charge_data.academic_period_id,
        StudentCharge.is_optional == True
    ).all()

    existing_ids = {row[0] for row in existing_charges}

    if existing_ids:
        raise HTTPException(
            status_code=400,
            detail="Optional charge already assigned to student ID(s): "
            + ", ".join(map(str, sorted(existing_ids)))
        )

    new_charges = []

    try:
        for student_id in student_ids:
            new_charge = StudentCharge(
                student_id=student_id,
                fee_head_id=charge_data.fee_head_id,
                academic_period_id=charge_data.academic_period_id,
                description=charge_data.description or fee_head.name,
                amount=charge_data.amount,
                due_date=charge_data.due_date,
                is_optional=True,
                source="optional"
            )

            db.add(new_charge)
            new_charges.append(new_charge)

        db.commit()

        for charge in new_charges:
            db.refresh(charge)

        return new_charges

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to assign optional charges"
        )


@router.get("/", response_model=list[OptionalChargeResponse])
def get_optional_charges(
    academic_period_id: int = None,
    db: Session = Depends(get_db),
    staff: User = Depends(get_staff)
):
    query = db.query(StudentCharge).filter(
        StudentCharge.is_optional == True
    )

    if academic_period_id is not None:
        query = query.filter(
            StudentCharge.academic_period_id == academic_period_id
        )

    return query.order_by(StudentCharge.id.desc()).all()