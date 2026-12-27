from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.students import Student
from app.models.student_charge import StudentCharge
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.academic_period import AcademicPeriod


router = APIRouter(
    prefix="/reports",
    tags=["Reports"]
)


@router.get("/dashboard")
def dashboard_statistics(db: Session = Depends(get_db)):
    total_students = db.query(func.count(Student.id)).filter(
        Student.is_active == True
    ).scalar() or 0

    total_charges = db.query(
        func.coalesce(func.sum(StudentCharge.amount), 0)
    ).scalar()

    total_collected = db.query(
        func.coalesce(func.sum(Payment.amount), 0)
    ).filter(
        Payment.status == "successful"
    ).scalar()

    total_outstanding = db.query(
        func.coalesce(
            func.sum(StudentCharge.amount - func.coalesce(
                db.query(
                    func.sum(PaymentAllocation.allocated_amount)
                ).join(
                    Payment,
                    Payment.id == PaymentAllocation.payment_id
                ).filter(
                    PaymentAllocation.charge_id == StudentCharge.id,
                    Payment.status == "successful"
                ).correlate(StudentCharge).scalar_subquery(),
                0
            )),
            0
        )
    ).scalar()

    today = date.today()

    today_collection = db.query(
        func.coalesce(func.sum(Payment.amount), 0)
    ).filter(
        Payment.status == "successful",
        Payment.payment_date == today
    ).scalar()

    monthly_collection = db.query(
        func.coalesce(func.sum(Payment.amount), 0)
    ).filter(
        Payment.status == "successful",
        func.strftime("%Y-%m", Payment.payment_date) == today.strftime("%Y-%m")
    ).scalar()

    total_payments = db.query(func.count(Payment.id)).filter(
        Payment.status == "successful"
    ).scalar() or 0

    return {
        "total_students": total_students,
        "total_charges": float(total_charges),
        "total_collected": float(total_collected),
        "total_outstanding": float(total_outstanding),
        "today_collection": float(today_collection),
        "monthly_collection": float(monthly_collection),
        "total_payments": total_payments
    }


@router.get("/collection-by-date")
def collection_by_date(
    start_date: date,
    end_date: date,
    db: Session = Depends(get_db)
):
    if start_date > end_date:
        return {"message": "Invalid date range", "collections": []}

    results = db.query(
        Payment.payment_date,
        func.sum(Payment.amount).label("total_collection"),
        func.count(Payment.id).label("payment_count")
    ).filter(
        Payment.status == "successful",
        Payment.payment_date >= start_date,
        Payment.payment_date <= end_date
    ).group_by(
        Payment.payment_date
    ).order_by(
        Payment.payment_date
    ).all()

    return {
        "start_date": start_date,
        "end_date": end_date,
        "collections": [
            {
                "date": row.payment_date,
                "total_collection": float(row.total_collection),
                "payment_count": row.payment_count
            }
            for row in results
        ]
    }


@router.get("/monthly-collection")
def monthly_collection(db: Session = Depends(get_db)):
    results = db.query(
        func.strftime("%Y-%m", Payment.payment_date).label("month"),
        func.sum(Payment.amount).label("total_collection"),
        func.count(Payment.id).label("payment_count")
    ).filter(
        Payment.status == "successful"
    ).group_by(
        func.strftime("%Y-%m", Payment.payment_date)
    ).order_by(
        func.strftime("%Y-%m", Payment.payment_date)
    ).all()

    return [
        {
            "month": row.month,
            "total_collection": float(row.total_collection),
            "payment_count": row.payment_count
        }
        for row in results
    ]


@router.get("/class-wise-outstanding")
def class_wise_outstanding(db: Session = Depends(get_db)):
    students = db.query(Student).filter(
        Student.is_active == True
    ).all()

    class_data = {}

    for student in students:
        class_name = student.class_name or "Unassigned"

        charges = db.query(
            func.coalesce(func.sum(StudentCharge.amount), 0)
        ).filter(
            StudentCharge.student_id == student.id
        ).scalar()

        paid = db.query(
            func.coalesce(func.sum(PaymentAllocation.allocated_amount), 0)
        ).join(
            Payment,
            Payment.id == PaymentAllocation.payment_id
        ).filter(
            PaymentAllocation.charge_id.in_(
                db.query(StudentCharge.id).filter(
                    StudentCharge.student_id == student.id
                )
            ),
            Payment.status == "successful"
        ).scalar()

        balance = max(
            Decimal(str(charges)) - Decimal(str(paid)),
            Decimal("0.00")
        )

        if class_name not in class_data:
            class_data[class_name] = {
                "class_name": class_name,
                "student_count": 0,
                "total_charges": Decimal("0.00"),
                "total_paid": Decimal("0.00"),
                "outstanding_balance": Decimal("0.00")
            }

        class_data[class_name]["student_count"] += 1
        class_data[class_name]["total_charges"] += Decimal(str(charges))
        class_data[class_name]["total_paid"] += Decimal(str(paid))
        class_data[class_name]["outstanding_balance"] += balance

    return [
        {
            **data,
            "total_charges": float(data["total_charges"]),
            "total_paid": float(data["total_paid"]),
            "outstanding_balance": float(data["outstanding_balance"])
        }
        for data in class_data.values()
    ]


@router.get("/student-collection/{student_id}")
def student_collection(
    student_id: int,
    db: Session = Depends(get_db)
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    payments = db.query(Payment).filter(
        Payment.student_id == student_id,
        Payment.status == "successful"
    ).order_by(
        Payment.payment_date.desc()
    ).all()

    return {
        "student_id": student.id,
        "student_name": student.full_name,
        "admission_no": student.admission_no,
        "total_collected": float(sum(
            (Decimal(str(payment.amount)) for payment in payments),
            Decimal("0.00")
        )),
        "payments": [
            {
                "receipt_number": payment.receipt_number,
                "amount": float(payment.amount),
                "payment_date": payment.payment_date,
                "payment_method": payment.payment_method,
                "reference_number": payment.reference_number
            }
            for payment in payments
        ]
    }


@router.get("/quarterly-collection")
def quarterly_collection(db: Session = Depends(get_db)):
    periods = db.query(AcademicPeriod).order_by(
        AcademicPeriod.start_date
    ).all()

    results = []

    for period in periods:
        charges = db.query(
            func.coalesce(func.sum(StudentCharge.amount), 0)
        ).filter(
            StudentCharge.academic_period_id == period.id
        ).scalar()

        paid = db.query(
            func.coalesce(func.sum(PaymentAllocation.allocated_amount), 0)
        ).join(
            Payment,
            Payment.id == PaymentAllocation.payment_id
        ).join(
            StudentCharge,
            StudentCharge.id == PaymentAllocation.charge_id
        ).filter(
            StudentCharge.academic_period_id == period.id,
            Payment.status == "successful"
        ).scalar()

        charges = Decimal(str(charges))
        paid = Decimal(str(paid))

        results.append({
            "academic_year": period.academic_year,
            "quarter": period.quarter,
            "start_date": period.start_date,
            "end_date": period.end_date,
            "total_charges": float(charges),
            "total_collected": float(paid),
            "outstanding_balance": float(max(
                charges - paid,
                Decimal("0.00")
            ))
        })

    return results