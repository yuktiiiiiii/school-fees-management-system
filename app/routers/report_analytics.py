from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from decimal import Decimal
from io import StringIO
import csv

from app.database import get_db
from app.models.students import Student
from app.models.student_charge import StudentCharge
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.academic_period import AcademicPeriod
from app.models.invoice import Invoice
from app.routers.auth import get_current_user


router = APIRouter(
    prefix="/analytics",
    tags=["Reports & Analytics"]
)


ZERO = Decimal("0.00")


def get_staff(current_user):
    if current_user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Access restricted to admin and accountant"
        )

    return current_user


def money(value):
    return Decimal(str(value or 0))


def get_period(db, academic_period_id):
    if academic_period_id is None:
        return None

    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == academic_period_id
    ).first()

    if not period:
        raise HTTPException(
            status_code=404,
            detail="Academic period not found"
        )

    return period


def get_paid_amount(db, charge_id):
    paid_amount = db.query(
        func.coalesce(
            func.sum(PaymentAllocation.allocated_amount),
            0
        )
    ).join(
        Payment,
        Payment.id == PaymentAllocation.payment_id
    ).filter(
        PaymentAllocation.charge_id == charge_id,
        Payment.status == "successful"
    ).scalar()

    return money(paid_amount)


def get_student_balance(db, student_id, period=None):
    query = db.query(StudentCharge).filter(
        StudentCharge.student_id == student_id
    )

    if period:
        query = query.outerjoin(
            AcademicPeriod,
            StudentCharge.academic_period_id == AcademicPeriod.id
        ).filter(
            (
                AcademicPeriod.end_date <= period.end_date
            ) | (
                StudentCharge.academic_period_id.is_(None)
            )
        )

    charges = query.all()

    total_charged = ZERO
    total_paid = ZERO

    for charge in charges:
        charged = money(charge.amount)
        paid = get_paid_amount(db, charge.id)

        total_charged += charged
        total_paid += min(paid, charged)

    outstanding = max(
        total_charged - total_paid,
        ZERO
    )

    return {
        "total_charged": total_charged,
        "total_paid": total_paid,
        "outstanding": outstanding
    }


def get_billed_amount(db, student_id=None, period=None):
    query = db.query(
        func.coalesce(
            func.sum(Invoice.total_amount),
            0
        )
    )

    if student_id is not None:
        query = query.filter(
            Invoice.student_id == student_id
        )

    if period:
        query = query.filter(
            Invoice.academic_period_id == period.id
        )

    return money(query.scalar())


def get_collected_amount(db, student_id=None, period=None):
    query = db.query(
        func.coalesce(
            func.sum(Payment.amount),
            0
        )
    ).filter(
        Payment.status == "successful"
    )

    if student_id is not None:
        query = query.filter(
            Payment.student_id == student_id
        )

    if period:
        query = query.filter(
            Payment.payment_date >= period.start_date,
            Payment.payment_date <= period.end_date
        )

    return money(query.scalar())


def get_successful_payment_count(db, period=None):
    query = db.query(
        func.count(Payment.id)
    ).filter(
        Payment.status == "successful"
    )

    if period:
        query = query.filter(
            Payment.payment_date >= period.start_date,
            Payment.payment_date <= period.end_date
        )

    return query.scalar() or 0


@router.get("/summary")
def analytics_summary(
    academic_period_id: int = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    get_staff(current_user)

    period = get_period(
        db,
        academic_period_id
    )

    total_billed = get_billed_amount(
        db,
        period=period
    )

    total_collected = get_collected_amount(
        db,
        period=period
    )

    students = db.query(Student).filter(
        Student.is_active == True
    ).all()

    total_outstanding = ZERO
    defaulter_count = 0

    for student in students:
        balance = get_student_balance(
            db,
            student.id,
            period
        )

        total_outstanding += balance["outstanding"]

        if balance["outstanding"] > ZERO:
            defaulter_count += 1

    return {
        "academic_period": (
            {
                "id": period.id,
                "academic_year": period.academic_year,
                "quarter": period.quarter
            } if period else None
        ),
        "total_billed": float(total_billed),
        "total_collected": float(total_collected),
        "total_outstanding": float(total_outstanding),
        "defaulter_count": defaulter_count,
        "successful_payments": get_successful_payment_count(
            db,
            period
        )
    }


@router.get("/collections/by-class")
def collections_by_class(
    academic_period_id: int = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    get_staff(current_user)

    period = get_period(
        db,
        academic_period_id
    )

    students = db.query(Student).filter(
        Student.is_active == True
    ).all()

    result = {}

    for student in students:
        class_name = student.class_name or "Unassigned"

        if class_name not in result:
            result[class_name] = {
                "class_name": class_name,
                "students": 0,
                "billed": ZERO,
                "collected": ZERO,
                "outstanding": ZERO
            }

        row = result[class_name]

        row["students"] += 1

        row["billed"] += get_billed_amount(
            db,
            student_id=student.id,
            period=period
        )

        row["collected"] += get_collected_amount(
            db,
            student_id=student.id,
            period=period
        )

        balance = get_student_balance(
            db,
            student.id,
            period
        )

        row["outstanding"] += balance["outstanding"]

    return [
        {
            key: float(value) if isinstance(value, Decimal) else value
            for key, value in row.items()
        }
        for row in result.values()
    ]


@router.get("/collections/by-period")
def collections_by_period(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    get_staff(current_user)

    periods = db.query(AcademicPeriod).order_by(
        AcademicPeriod.start_date
    ).all()

    result = []

    for period in periods:
        billed = get_billed_amount(
            db,
            period=period
        )

        collected = get_collected_amount(
            db,
            period=period
        )

        result.append({
            "academic_period_id": period.id,
            "academic_year": period.academic_year,
            "quarter": period.quarter,
            "start_date": period.start_date,
            "end_date": period.end_date,
            "billed": float(billed),
            "collected": float(collected)
        })

    return result


@router.get("/defaulters")
def fee_defaulters(
    academic_period_id: int = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    get_staff(current_user)

    period = get_period(
        db,
        academic_period_id
    )

    students = db.query(Student).filter(
        Student.is_active == True
    ).all()

    result = []

    for student in students:
        balance = get_student_balance(
            db,
            student.id,
            period
        )

        if balance["outstanding"] <= ZERO:
            continue

        result.append({
            "student_id": student.id,
            "admission_no": student.admission_no,
            "student_name": student.full_name,
            "class_name": student.class_name,
            "section": student.section,
            "guardian_name": student.guardian_name,
            "phone": student.phone,
            "total_charged": float(balance["total_charged"]),
            "total_paid": float(balance["total_paid"]),
            "outstanding": float(balance["outstanding"])
        })

    result.sort(
        key=lambda item: item["outstanding"],
        reverse=True
    )

    return result


@router.get("/export/defaulters.csv")
def export_defaulters(
    academic_period_id: int = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    records = fee_defaulters(
        academic_period_id=academic_period_id,
        db=db,
        current_user=current_user
    )

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Admission Number",
        "Student Name",
        "Class",
        "Section",
        "Guardian",
        "Phone",
        "Total Charged",
        "Total Paid",
        "Outstanding"
    ])

    for record in records:
        writer.writerow([
            record["admission_no"],
            record["student_name"],
            record["class_name"],
            record["section"],
            record["guardian_name"],
            record["phone"],
            record["total_charged"],
            record["total_paid"],
            record["outstanding"]
        ])

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                "attachment; filename=fee_defaulters.csv"
        }
    )


@router.get("/export/collections.csv")
def export_collections(
    academic_period_id: int = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    get_staff(current_user)

    period = get_period(
        db,
        academic_period_id
    )

    query = db.query(Payment).filter(
        Payment.status == "successful"
    )

    if period:
        query = query.filter(
            Payment.payment_date >= period.start_date,
            Payment.payment_date <= period.end_date
        )

    payments = query.order_by(
        Payment.payment_date.desc()
    ).all()

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Receipt Number",
        "Student ID",
        "Payment Date",
        "Payment Method",
        "Reference Number",
        "Amount",
        "Status"
    ])

    for payment in payments:
        writer.writerow([
            payment.receipt_number,
            payment.student_id,
            payment.payment_date,
            payment.payment_method,
            payment.reference_number,
            payment.amount,
            payment.status
        ])

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                "attachment; filename=fee_collections.csv"
        }
    )