from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.user import User
from app.models.students import Student
from app.models.student_charge import StudentCharge
from app.models.academic_period import AcademicPeriod
from app.models.fee_head import FeeHead
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.invoice import Invoice
from app.models.hostel import StudentHostelAllocation
from app.schemas.parent import ParentAccountCreate
from app.routers.auth import get_current_user, get_admin
from app.security import hash_password


router = APIRouter(
    prefix="/parents",
    tags=["Parent Portal"]
)


def get_parent(user: User = Depends(get_current_user)):
    if user.role != "parent":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Parent access required"
        )

    if not user.student_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No student is linked to this parent account"
        )

    return user


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_parent_account(
    account: ParentAccountCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    username = account.username.strip()
    email = str(account.email).strip().lower()

    student = db.query(Student).filter(
        Student.id == account.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student not found"
        )

    existing_user = db.query(User).filter(
        (User.username == username) |
        (User.email == email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already exists"
        )

    existing_parent = db.query(User).filter(
        User.student_id == student.id,
        User.role == "parent"
    ).first()

    if existing_parent:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A parent account is already linked to this student"
        )

    parent = User(
        username=username,
        email=email,
        hashed_password=hash_password(account.password),
        role="parent",
        student_id=student.id,
        is_active=True
    )

    try:
        db.add(parent)
        db.commit()
        db.refresh(parent)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username, email, or parent account already exists"
        )

    return {
        "message": "Parent account created successfully",
        "parent_id": parent.id,
        "username": parent.username,
        "student_id": student.id,
        "student_name": student.full_name
    }


@router.get("/dashboard")
def parent_dashboard(
    db: Session = Depends(get_db),
    parent: User = Depends(get_parent)
):
    student = db.query(Student).filter(
        Student.id == parent.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Linked student not found"
        )

    charges = db.query(StudentCharge).filter(
        StudentCharge.student_id == student.id
    ).all()

    charge_details = []
    total_charges = 0.0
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

        paid_amount = sum(
            float(allocation.allocated_amount)
            for allocation in allocations
        )

        charge_amount = float(charge.amount)
        paid_amount = min(paid_amount, charge_amount)
        outstanding = max(charge_amount - paid_amount, 0.0)

        total_charges += charge_amount
        total_paid += paid_amount

        fee_head = db.query(FeeHead).filter(
            FeeHead.id == charge.fee_head_id
        ).first()

        period = None

        if charge.academic_period_id:
            period = db.query(AcademicPeriod).filter(
                AcademicPeriod.id == charge.academic_period_id
            ).first()

        charge_details.append({
            "charge_id": charge.id,
            "fee_head": fee_head.name if fee_head else "Other",
            "description": charge.description,
            "amount": charge_amount,
            "paid": paid_amount,
            "outstanding": outstanding,
            "due_date": charge.due_date,
            "academic_year": period.academic_year if period else None,
            "quarter": period.quarter if period else None,
            "is_optional": charge.is_optional
        })

    payments = db.query(Payment).filter(
        Payment.student_id == student.id
    ).order_by(
        Payment.payment_date.desc()
    ).all()

    payment_history = [
        {
            "payment_id": payment.id,
            "receipt_number": payment.receipt_number,
            "amount": float(payment.amount),
            "payment_date": payment.payment_date,
            "payment_method": payment.payment_method,
            "reference_number": payment.reference_number,
            "status": payment.status
        }
        for payment in payments
    ]

    invoices = db.query(Invoice).filter(
        Invoice.student_id == student.id
    ).order_by(
        Invoice.invoice_date.desc()
    ).all()

    invoice_history = [
        {
            "invoice_id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "invoice_date": invoice.invoice_date,
            "due_date": invoice.due_date,
            "total_amount": float(invoice.total_amount),
            "status": invoice.status
        }
        for invoice in invoices
    ]

    allocation = db.query(StudentHostelAllocation).filter(
        StudentHostelAllocation.student_id == student.id,
        StudentHostelAllocation.is_active == True
    ).order_by(
        StudentHostelAllocation.allocated_on.desc()
    ).first()

    hostel_details = None

    if allocation:
        room = allocation.room
        hostel = room.hostel

        hostel_details = {
            "hostel_name": hostel.name,
            "hostel_type": hostel.hostel_type,
            "room_number": room.room_number,
            "floor": room.floor,
            "allocated_on": allocation.allocated_on,
            "vacated_on": allocation.vacated_on
        }

    return {
        "student": {
            "id": student.id,
            "admission_no": student.admission_no,
            "full_name": student.full_name,
            "class_name": student.class_name,
            "section": student.section,
            "guardian_name": student.guardian_name,
            "status": student.status
        },
        "fee_summary": {
            "total_charges": total_charges,
            "total_paid": total_paid,
            "outstanding_balance": max(
                total_charges - total_paid,
                0.0
            )
        },
        "fee_details": charge_details,
        "payment_history": payment_history,
        "invoices": invoice_history,
        "hostel": hostel_details
    }