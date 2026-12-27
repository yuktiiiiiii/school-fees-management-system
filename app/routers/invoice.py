from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from decimal import Decimal
from datetime import date
import uuid

from app.database import get_db
from app.routers.auth import get_current_user
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.student_charge import StudentCharge
from app.models.students import Student
from app.models.academic_period import AcademicPeriod
from app.models.payment_allocation import PaymentAllocation
from app.models.payment import Payment
from app.models.fee_head import FeeHead
from app.schemas.invoice import InvoiceCreate, InvoiceResponse


router = APIRouter(
    prefix="/invoices",
    tags=["Invoice Management"]
)


ZERO = Decimal("0.00")


def get_staff(current_user=Depends(get_current_user)):
    if current_user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    return current_user


def get_charge_balance(db: Session, charge: StudentCharge):
    paid_amount = db.query(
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

    total_amount = Decimal(str(charge.amount))
    paid_amount = Decimal(str(paid_amount or 0))

    balance = total_amount - paid_amount

    return max(balance, ZERO)


def generate_student_invoice(
    db: Session,
    student: Student,
    period: AcademicPeriod,
    invoice_date: date,
    due_date: date
):
    existing_invoice = db.query(Invoice).filter(
        Invoice.student_id == student.id,
        Invoice.academic_period_id == period.id
    ).first()

    recurring_heads = db.query(FeeHead).filter(
        FeeHead.is_recurring == True,
        FeeHead.is_active == True
    ).all()

    for head in recurring_heads:
        existing_charge = db.query(StudentCharge).filter(
            StudentCharge.student_id == student.id,
            StudentCharge.fee_head_id == head.id,
            StudentCharge.academic_period_id == period.id,
            StudentCharge.is_optional == False,
            StudentCharge.source == "regular"
        ).first()

        if not existing_charge:
            new_charge = StudentCharge(
                student_id=student.id,
                fee_head_id=head.id,
                academic_period_id=period.id,
                description=head.name,
                amount=head.default_amount,
                due_date=due_date,
                is_optional=False,
                source="regular"
            )

            db.add(new_charge)

    db.flush()

    charges = db.query(StudentCharge).join(
        AcademicPeriod,
        StudentCharge.academic_period_id == AcademicPeriod.id
    ).filter(
        StudentCharge.student_id == student.id,
        AcademicPeriod.start_date <= period.end_date
    ).order_by(
        AcademicPeriod.start_date,
        StudentCharge.id
    ).all()

    new_items = []
    new_total = ZERO

    for charge in charges:

        already_in_current_invoice = False

        if existing_invoice:
            already_in_current_invoice = db.query(
                InvoiceItem.id
            ).filter(
                InvoiceItem.invoice_id == existing_invoice.id,
                InvoiceItem.charge_id == charge.id
            ).first() is not None

        if already_in_current_invoice:
            continue

        balance = get_charge_balance(db, charge)

        if balance <= ZERO:
            continue

        new_items.append(
            InvoiceItem(
                charge_id=charge.id,
                amount=balance
            )
        )

        new_total += balance

    if not new_items:
        return None

    if existing_invoice:
        invoice = existing_invoice

        invoice.total_amount = (
            Decimal(str(invoice.total_amount or 0))
            + new_total
        )

        if invoice.status == "paid":
            invoice.status = "partial"

    else:
        invoice = Invoice(
            invoice_number=f"INV-{uuid.uuid4().hex[:10].upper()}",
            student_id=student.id,
            academic_period_id=period.id,
            invoice_date=invoice_date,
            due_date=due_date,
            total_amount=new_total,
            status="unpaid"
        )

        db.add(invoice)
        db.flush()

    for item in new_items:
        item.invoice_id = invoice.id
        db.add(item)

    db.flush()

    return invoice


@router.post("/", response_model=InvoiceResponse)
def create_invoice(
    invoice_data: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    student = db.query(Student).filter(
        Student.id == invoice_data.student_id,
        Student.is_active == True,
        Student.status == "Active"
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Active student not found"
        )

    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == invoice_data.academic_period_id
    ).first()

    if not period:
        raise HTTPException(
            status_code=404,
            detail="Academic period not found"
        )

    try:
        invoice = generate_student_invoice(
            db,
            student,
            period,
            invoice_data.invoice_date,
            invoice_data.due_date
        )

        if not invoice:
            db.rollback()

            raise HTTPException(
                status_code=400,
                detail="Invoice already exists or there are no new outstanding charges"
            )

        db.commit()
        db.refresh(invoice)

        return invoice

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


@router.post("/generate-quarterly")
def generate_quarterly_invoices(
    academic_period_id: int,
    invoice_date: date,
    due_date: date,
    student_id: int | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == academic_period_id
    ).first()

    if not period:
        raise HTTPException(
            status_code=404,
            detail="Academic period not found"
        )

    student_query = db.query(Student).filter(
        Student.is_active == True,
        Student.status == "Active"
    )

    if student_id is not None:
        student_query = student_query.filter(
            Student.id == student_id
        )

    students = student_query.order_by(Student.id).all()

    if student_id is not None and not students:
        raise HTTPException(
            status_code=404,
            detail="Active student not found"
        )

    generated = []
    skipped = []

    try:
        for student in students:

            invoice = generate_student_invoice(
                db,
                student,
                period,
                invoice_date,
                due_date
            )

            if invoice:
                generated.append({
                    "student_id": student.id,
                    "invoice_id": invoice.id,
                    "invoice_number": invoice.invoice_number,
                    "total_amount": str(invoice.total_amount)
                })

            else:
                skipped.append({
                    "student_id": student.id,
                    "reason": "No new outstanding charges"
                })

        db.commit()

        return {
            "academic_period": (
                period.academic_year
                + " - "
                + period.quarter
            ),
            "total_students": len(students),
            "generated_count": len(generated),
            "skipped_count": len(skipped),
            "generated": generated,
            "skipped": skipped
        }

    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[InvoiceResponse])
def get_all_invoices(
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    return db.query(Invoice).order_by(
        Invoice.id.desc()
    ).all()


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id
    ).first()

    if not invoice:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found"
        )

    return invoice