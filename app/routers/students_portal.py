from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.students import Student
from app.models.student_charge import StudentCharge
from app.models.fee_head import FeeHead
from app.models.academic_period import AcademicPeriod
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.invoice import Invoice
from app.routers.auth import get_current_user


router = APIRouter(
    prefix="/student-portal",
    tags=["Student and Alumni Portal"]
)


@router.get("/dashboard")
def student_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in ["student", "alumni"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student or Alumni access required"
        )

    if not current_user.student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No student record linked to this account"
        )

    student = db.query(Student).filter(
        Student.id == current_user.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student record not found"
        )

    charges = db.query(StudentCharge).filter(
        StudentCharge.student_id == student.id
    ).all()

    charge_details = []
    total_amount = 0.0
    total_paid = 0.0

    for charge in charges:
        allocations = db.query(PaymentAllocation).join(
            Payment,
            Payment.id == PaymentAllocation.payment_id
        ).filter(
            PaymentAllocation.charge_id == charge.id,
            Payment.student_id == student.id,
            Payment.status == "successful"
        ).all()

        allocated_amount = sum(
            float(allocation.allocated_amount)
            for allocation in allocations
        )

        amount = float(charge.amount)
        paid_amount = min(allocated_amount, amount)
        outstanding = max(amount - paid_amount, 0.0)

        fee_head = db.query(FeeHead).filter(
            FeeHead.id == charge.fee_head_id
        ).first()

        period = None

        if charge.academic_period_id:
            period = db.query(AcademicPeriod).filter(
                AcademicPeriod.id == charge.academic_period_id
            ).first()

        total_amount += amount
        total_paid += paid_amount

        charge_details.append({
            "charge_id": charge.id,
            "fee_head": fee_head.name if fee_head else "Other",
            "description": charge.description,
            "academic_year": period.academic_year if period else None,
            "quarter": period.quarter if period else None,
            "amount": amount,
            "paid": paid_amount,
            "outstanding": outstanding,
            "due_date": str(charge.due_date) if charge.due_date else None,
            "is_optional": charge.is_optional
        })

    payments = db.query(Payment).filter(
        Payment.student_id == student.id,
        Payment.status == "successful"
    ).order_by(
        Payment.payment_date.desc()
    ).all()

    invoices = db.query(Invoice).filter(
        Invoice.student_id == student.id
    ).order_by(
        Invoice.invoice_date.desc()
    ).all()

    return {
        "student": {
            "id": student.id,
            "admission_no": student.admission_no,
            "full_name": student.full_name,
            "class_name": student.class_name,
            "section": student.section,
            "status": student.status
        },
        "fee_summary": {
            "total_amount": total_amount,
            "total_paid": total_paid,
            "outstanding": max(total_amount - total_paid, 0.0)
        },
        "fee_details": charge_details,
        "payment_history": [
            {
                "payment_id": payment.id,
                "receipt_number": payment.receipt_number,
                "amount": float(payment.amount),
                "payment_date": str(payment.payment_date),
                "payment_method": payment.payment_method
            }
            for payment in payments
        ],
        "invoices": [
            {
                "invoice_id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "invoice_date": str(invoice.invoice_date),
                "due_date": str(invoice.due_date),
                "total_amount": float(invoice.total_amount),
                "status": invoice.status
            }
            for invoice in invoices
        ]
    }