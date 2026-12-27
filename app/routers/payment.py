from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.student_charge import StudentCharge
from app.models.students import Student
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.schemas.payment import PaymentCreate, PaymentResponse
from app.routers.auth import get_current_user


router = APIRouter(
    prefix="/payments",
    tags=["Payment Management"]
)


def check_staff(user):
    if user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Staff access required"
        )


def money(value):
    return Decimal(str(value or 0)).quantize(
        Decimal("0.01")
    )


def get_charge_allocations(db: Session, charge_id: int):
    return db.query(
        PaymentAllocation
    ).join(
        Payment,
        Payment.id == PaymentAllocation.payment_id
    ).filter(
        PaymentAllocation.charge_id == charge_id,
        Payment.status == "successful"
    ).order_by(
        Payment.payment_date,
        Payment.id,
        PaymentAllocation.id
    ).all()


def get_charge_remaining(db: Session, charge: StudentCharge):
    successful_allocations = get_charge_allocations(
        db,
        charge.id
    )

    total_paid = sum(
        (
            money(item.allocated_amount)
            for item in successful_allocations
        ),
        Decimal("0.00")
    )

    return max(
        money(charge.amount) - total_paid,
        Decimal("0.00")
    )


def get_invoice_item_balances(db: Session, charge_id: int):
    items = db.query(InvoiceItem).join(
        Invoice,
        Invoice.id == InvoiceItem.invoice_id
    ).filter(
        InvoiceItem.charge_id == charge_id
    ).order_by(
        Invoice.invoice_date,
        Invoice.id,
        InvoiceItem.id
    ).all()

    allocations = get_charge_allocations(
        db,
        charge_id
    )

    paid_by_item = {
        item.id: Decimal("0.00")
        for item in items
    }

    item_map = {
        item.id: item
        for item in items
    }

    legacy_paid = Decimal("0.00")

    for allocation in allocations:
        amount = money(allocation.allocated_amount)

        if allocation.invoice_item_id:
            linked_item = item_map.get(
                allocation.invoice_item_id
            )

            if (
                linked_item
                and linked_item.charge_id == charge_id
            ):
                paid_by_item[linked_item.id] += amount
                continue

        legacy_paid += amount

    for item in items:
        if legacy_paid <= 0:
            break

        item_amount = money(item.amount)

        already_paid = min(
            paid_by_item[item.id],
            item_amount
        )

        remaining = max(
            item_amount - already_paid,
            Decimal("0.00")
        )

        applied = min(
            legacy_paid,
            remaining
        )

        paid_by_item[item.id] += applied
        legacy_paid -= applied

    balances = []

    for item in items:
        amount = money(item.amount)

        paid = min(
            paid_by_item[item.id],
            amount
        )

        balances.append({
            "item": item,
            "remaining": max(
                amount - paid,
                Decimal("0.00")
            )
        })

    return balances


def allocate_to_invoice_items(
    db: Session,
    payment_id: int,
    charge_id: int,
    amount: Decimal
):
    balances = get_invoice_item_balances(
        db,
        charge_id
    )

    remaining_payment = amount

    for entry in balances:
        if remaining_payment <= 0:
            break

        item = entry["item"]
        item_remaining = entry["remaining"]

        if item_remaining <= 0:
            continue

        allocated = min(
            remaining_payment,
            item_remaining
        )

        db.add(
            PaymentAllocation(
                payment_id=payment_id,
                charge_id=charge_id,
                invoice_item_id=item.id,
                allocated_amount=allocated
            )
        )

        remaining_payment -= allocated

    if remaining_payment > 0:
        db.add(
            PaymentAllocation(
                payment_id=payment_id,
                charge_id=charge_id,
                invoice_item_id=None,
                allocated_amount=remaining_payment
            )
        )


@router.post("/", response_model=PaymentResponse)
def create_payment(
    payment_data: PaymentCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    check_staff(user)

    student = db.query(Student).filter(
        Student.id == payment_data.student_id,
        Student.is_active == True
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Active student not found"
        )

    if not payment_data.allocations:
        raise HTTPException(
            status_code=400,
            detail="At least one fee allocation is required"
        )

    total_allocated = sum(
        (
            money(item.allocated_amount)
            for item in payment_data.allocations
        ),
        Decimal("0.00")
    )

    payment_amount = money(payment_data.amount)

    if total_allocated != payment_amount:
        raise HTTPException(
            status_code=400,
            detail="Payment amount must equal total allocated amount"
        )

    charge_ids = [
        item.charge_id
        for item in payment_data.allocations
    ]

    if len(charge_ids) != len(set(charge_ids)):
        raise HTTPException(
            status_code=400,
            detail="Duplicate charge allocations are not allowed"
        )

    try:
        charges = {}

        for allocation in payment_data.allocations:

            charge = db.query(StudentCharge).filter(
                StudentCharge.id == allocation.charge_id,
                StudentCharge.student_id == student.id
            ).with_for_update().first()

            if not charge:
                raise HTTPException(
                    status_code=404,
                    detail=f"Fee charge {allocation.charge_id} not found for this student"
                )

            requested_amount = money(
                allocation.allocated_amount
            )

            if requested_amount <= 0:
                raise HTTPException(
                    status_code=400,
                    detail="Allocated amount must be greater than zero"
                )

            remaining = get_charge_remaining(
                db,
                charge
            )

            if requested_amount > remaining:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Payment exceeds outstanding balance "
                        f"for charge {charge.id}. "
                        f"Outstanding: {remaining}"
                    )
                )

            charges[charge.id] = {
                "charge": charge,
                "amount": requested_amount
            }

        payment = Payment(
            receipt_number=f"REC-{uuid4().hex[:12].upper()}",
            student_id=student.id,
            amount=payment_amount,
            payment_date=payment_data.payment_date,
            payment_method=payment_data.payment_method,
            reference_number=payment_data.reference_number,
            status="successful"
        )

        db.add(payment)
        db.flush()

        for charge_id, details in charges.items():
            allocate_to_invoice_items(
                db=db,
                payment_id=payment.id,
                charge_id=charge_id,
                amount=details["amount"]
            )

        db.flush()

        from app.routers.reconciliation import (
            calculate_invoice_balances
        )

        invoice_balances = calculate_invoice_balances(
            db,
            student.id
        )

        for invoice_data in invoice_balances:
            invoice = db.query(Invoice).filter(
                Invoice.id == invoice_data["id"]
            ).first()

            if invoice:
                invoice.status = invoice_data["status"]

        db.commit()
        db.refresh(payment)

        return payment

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Payment could not be processed"
        )


@router.get("/", response_model=list[PaymentResponse])
def get_payments(
    student_id: int = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    check_staff(user)

    query = db.query(Payment)

    if student_id is not None:
        query = query.filter(
            Payment.student_id == student_id
        )

    return query.order_by(
        Payment.id.desc()
    ).all()


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    check_staff(user)

    payment = db.query(Payment).filter(
        Payment.id == payment_id
    ).first()

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return payment