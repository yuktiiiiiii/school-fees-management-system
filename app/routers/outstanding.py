from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from decimal import Decimal

from app.database import get_db
from app.routers.auth import get_current_user
from app.models.students import Student
from app.models.student_charge import StudentCharge
from app.models.academic_period import AcademicPeriod
from app.models.fee_head import FeeHead
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation

router = APIRouter(
    prefix="/outstanding",
    tags=["Outstanding Management"]
)


def get_staff(current_user=Depends(get_current_user)):
    if current_user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    return current_user


def get_charge_balance(db: Session, charge):
    paid = db.query(
        func.coalesce(
            func.sum(PaymentAllocation.allocated_amount),
            0
        )
    ).join(
        Payment,
        Payment.id == PaymentAllocation.payment_id
    ).filter(
        PaymentAllocation.charge_id == charge.id,
        Payment.status == "successful"
    ).scalar()

    amount = Decimal(str(charge.amount))
    paid = Decimal(str(paid))

    return {
        "amount": amount,
        "paid": paid,
        "outstanding": max(amount - paid, Decimal("0.00"))
    }


def get_student_outstanding(db: Session, student, period=None):
    query = db.query(StudentCharge).filter(
        StudentCharge.student_id == student.id
    )

    if period:
        query = query.join(
            AcademicPeriod,
            StudentCharge.academic_period_id == AcademicPeriod.id
        ).filter(
            AcademicPeriod.end_date <= period.end_date
        )

    charges = query.all()

    total_amount = Decimal("0.00")
    total_paid = Decimal("0.00")
    total_outstanding = Decimal("0.00")
    details = []

    for charge in charges:
        balance = get_charge_balance(db, charge)

        if balance["outstanding"] <= 0:
            status = "paid"
        elif balance["paid"] > 0:
            status = "partial"
        else:
            status = "unpaid"

        total_amount += balance["amount"]
        total_paid += balance["paid"]
        total_outstanding += balance["outstanding"]

        fee_head = db.query(FeeHead).filter(
            FeeHead.id == charge.fee_head_id
        ).first()

        details.append({
            "charge_id": charge.id,
            "fee_head": fee_head.name if fee_head else "Unknown",
            "description": charge.description,
            "amount": str(balance["amount"]),
            "paid": str(balance["paid"]),
            "outstanding": str(balance["outstanding"]),
            "due_date": charge.due_date,
            "academic_period_id": charge.academic_period_id,
            "status": status
        })

    return {
        "student_id": student.id,
        "admission_no": student.admission_no,
        "student_name": student.full_name,
        "class_name": student.class_name,
        "section": student.section,
        "total_amount": str(total_amount),
        "total_paid": str(total_paid),
        "total_outstanding": str(total_outstanding),
        "status": (
            "paid" if total_outstanding == 0
            else "partial" if total_paid > 0
            else "unpaid"
        ),
        "charges": details
    }


@router.get("/")
def get_all_outstanding(
    academic_period_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    period = None

    if academic_period_id is not None:
        period = db.query(AcademicPeriod).filter(
            AcademicPeriod.id == academic_period_id
        ).first()

        if not period:
            raise HTTPException(
                status_code=404,
                detail="Academic period not found"
            )

    students = db.query(Student).filter(
        Student.is_active == True
    ).order_by(Student.class_name, Student.full_name).all()

    results = []

    for student in students:
        summary = get_student_outstanding(
            db,
            student,
            period
        )

        if Decimal(summary["total_outstanding"]) > 0:
            results.append(summary)

    return {
        "academic_period": (
            f"{period.academic_year} - {period.quarter}"
            if period else "All periods"
        ),
        "student_count": len(results),
        "total_outstanding": str(
            sum(
                (Decimal(item["total_outstanding"]) for item in results),
                Decimal("0.00")
            )
        ),
        "students": results
    }


@router.get("/student/{student_id}")
def get_student_outstanding_details(
    student_id: int,
    academic_period_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    period = None

    if academic_period_id is not None:
        period = db.query(AcademicPeriod).filter(
            AcademicPeriod.id == academic_period_id
        ).first()

        if not period:
            raise HTTPException(
                status_code=404,
                detail="Academic period not found"
            )

    return get_student_outstanding(
        db,
        student,
        period
    )


@router.get("/class/{class_name}")
def get_class_outstanding(
    class_name: str,
    academic_period_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    period = None

    if academic_period_id is not None:
        period = db.query(AcademicPeriod).filter(
            AcademicPeriod.id == academic_period_id
        ).first()

        if not period:
            raise HTTPException(
                status_code=404,
                detail="Academic period not found"
            )

    students = db.query(Student).filter(
        Student.class_name == class_name,
        Student.is_active == True
    ).order_by(Student.full_name).all()

    results = [
        get_student_outstanding(db, student, period)
        for student in students
    ]

    total_outstanding = sum(
        (
            Decimal(item["total_outstanding"])
            for item in results
        ),
        Decimal("0.00")
    )

    return {
        "class_name": class_name,
        "student_count": len(results),
        "total_outstanding": str(total_outstanding),
        "students": results
    }


@router.get("/summary")
def get_outstanding_summary(
    academic_period_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    period = None

    if academic_period_id is not None:
        period = db.query(AcademicPeriod).filter(
            AcademicPeriod.id == academic_period_id
        ).first()

        if not period:
            raise HTTPException(
                status_code=404,
                detail="Academic period not found"
            )

    students = db.query(Student).filter(
        Student.is_active == True
    ).all()

    total_amount = Decimal("0.00")
    total_paid = Decimal("0.00")
    total_outstanding = Decimal("0.00")

    paid_count = 0
    partial_count = 0
    unpaid_count = 0

    class_summary = {}

    for student in students:
        data = get_student_outstanding(
            db,
            student,
            period
        )

        amount = Decimal(data["total_amount"])
        paid = Decimal(data["total_paid"])
        outstanding = Decimal(data["total_outstanding"])

        total_amount += amount
        total_paid += paid
        total_outstanding += outstanding

        if outstanding == 0:
            paid_count += 1
        elif paid > 0:
            partial_count += 1
        else:
            unpaid_count += 1

        class_name = student.class_name

        if class_name not in class_summary:
            class_summary[class_name] = {
                "class_name": class_name,
                "total_students": 0,
                "total_amount": Decimal("0.00"),
                "total_paid": Decimal("0.00"),
                "total_outstanding": Decimal("0.00")
            }

        class_summary[class_name]["total_students"] += 1
        class_summary[class_name]["total_amount"] += amount
        class_summary[class_name]["total_paid"] += paid
        class_summary[class_name]["total_outstanding"] += outstanding

    formatted_classes = []

    for item in class_summary.values():
        formatted_classes.append({
            key: str(value) if isinstance(value, Decimal) else value
            for key, value in item.items()
        })

    return {
        "academic_period": (
            f"{period.academic_year} - {period.quarter}"
            if period else "All periods"
        ),
        "total_students": len(students),
        "paid_students": paid_count,
        "partially_paid_students": partial_count,
        "unpaid_students": unpaid_count,
        "total_amount": str(total_amount),
        "total_paid": str(total_paid),
        "total_outstanding": str(total_outstanding),
        "class_summary": formatted_classes
    }