from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.students import Student
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.student_charge import StudentCharge
from app.models.academic_period import AcademicPeriod
from app.routers.auth import get_current_user


router = APIRouter(
    prefix="/reconciliation",
    tags=["Payment Invoice Reconciliation"]
)


def check_staff(user):
    if user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Staff access required"
        )


def money(value):
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def calculate_invoice_balances(db: Session, student_id: int):
    invoices = db.query(Invoice).filter(
        Invoice.student_id == student_id
    ).order_by(
        Invoice.invoice_date,
        Invoice.id
    ).all()

    invoice_ids = [invoice.id for invoice in invoices]

    if not invoice_ids:
        return []

    items = db.query(InvoiceItem).filter(
        InvoiceItem.invoice_id.in_(invoice_ids)
    ).order_by(
        InvoiceItem.invoice_id,
        InvoiceItem.id
    ).all()

    charge_ids = list({
        item.charge_id for item in items
    })

    allocations = []

    if charge_ids:
        allocations = db.query(
            PaymentAllocation
        ).join(
            Payment,
            Payment.id == PaymentAllocation.payment_id
        ).filter(
            PaymentAllocation.charge_id.in_(charge_ids),
            Payment.status == "successful"
        ).order_by(
            Payment.payment_date,
            Payment.id,
            PaymentAllocation.id
        ).all()

    items_by_charge = {}

    for item in items:
        items_by_charge.setdefault(
            item.charge_id, []
        ).append(item)

    paid_by_item = {
        item.id: Decimal("0.00")
        for item in items
    }

    legacy_by_charge = {}

    item_map = {
        item.id: item for item in items
    }

    # First apply allocations explicitly linked to invoice items.
    for allocation in allocations:
        amount = money(allocation.allocated_amount)

        if amount <= 0:
            continue

        if allocation.invoice_item_id:
            linked_item = item_map.get(
                allocation.invoice_item_id
            )

            if (
                linked_item
                and linked_item.charge_id == allocation.charge_id
            ):
                paid_by_item[linked_item.id] += amount
                continue

        legacy_by_charge[allocation.charge_id] = (
            legacy_by_charge.get(
                allocation.charge_id,
                Decimal("0.00")
            ) + amount
        )

    # Distribute legacy allocations FIFO across invoice items.
    for charge_id, remaining_payment in legacy_by_charge.items():

        charge_items = items_by_charge.get(
            charge_id, []
        )

        for item in charge_items:
            if remaining_payment <= 0:
                break

            item_amount = money(item.amount)

            already_paid = min(
                paid_by_item[item.id],
                item_amount
            )

            item_remaining = max(
                item_amount - already_paid,
                Decimal("0.00")
            )

            applied = min(
                remaining_payment,
                item_remaining
            )

            paid_by_item[item.id] += applied
            remaining_payment -= applied

    results = []

    for invoice in invoices:

        invoice_items = [
            item for item in items
            if item.invoice_id == invoice.id
        ]

        item_results = []

        total_amount = Decimal("0.00")
        total_paid = Decimal("0.00")

        for item in invoice_items:

            amount = money(item.amount)

            paid = min(
                paid_by_item[item.id],
                amount
            )

            outstanding = max(
                amount - paid,
                Decimal("0.00")
            )

            total_amount += amount
            total_paid += paid

            charge = db.query(StudentCharge).filter(
                StudentCharge.id == item.charge_id
            ).first()

            item_results.append({
                "invoice_item_id": item.id,
                "charge_id": item.charge_id,
                "description": (
                    charge.description
                    if charge and charge.description
                    else "Fee Charge"
                ),
                "amount": float(amount),
                "paid_amount": float(paid),
                "outstanding_amount": float(outstanding),
                "status": (
                    "paid" if outstanding == 0
                    else "partial" if paid > 0
                    else "unpaid"
                )
            })

        invoice_outstanding = max(
            total_amount - total_paid,
            Decimal("0.00")
        )

        results.append({
            "id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "academic_period_id": invoice.academic_period_id,
            "invoice_date": invoice.invoice_date,
            "due_date": invoice.due_date,
            "total_amount": float(total_amount),
            "paid_amount": float(total_paid),
            "outstanding_amount": float(invoice_outstanding),
            "status": (
                "paid" if invoice_outstanding == 0
                else "partial" if total_paid > 0
                else "unpaid"
            ),
            "items": item_results
        })

    return results


@router.get("/student/{student_id}")
def get_student_reconciliation(
    student_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    check_staff(user)

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    invoices = calculate_invoice_balances(
        db,
        student_id
    )

    total_billed = sum(
        money(invoice["total_amount"])
        for invoice in invoices
    )

    total_paid = sum(
        money(invoice["paid_amount"])
        for invoice in invoices
    )

    total_outstanding = max(
        total_billed - total_paid,
        Decimal("0.00")
    )

    return {
        "student": {
            "id": student.id,
            "admission_no": student.admission_no,
            "full_name": student.full_name,
            "class_name": student.class_name,
            "section": student.section
        },
        "summary": {
            "total_billed": float(total_billed),
            "total_paid": float(total_paid),
            "total_outstanding": float(total_outstanding)
        },
        "invoices": invoices
    }


@router.post("/student/{student_id}/sync")
def sync_student_reconciliation(
    student_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    check_staff(user)

    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    invoice_balances = calculate_invoice_balances(
        db,
        student_id
    )

    updated = 0

    try:
        for invoice_data in invoice_balances:

            invoice = db.query(Invoice).filter(
                Invoice.id == invoice_data["id"]
            ).first()

            if not invoice:
                continue

            invoice.status = invoice_data["status"]
            updated += 1

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Invoice reconciliation failed"
        )

    return {
        "message": "Reconciliation completed",
        "student_id": student_id,
        "invoices_updated": updated,
        "summary": {
            "total_billed": sum(
                item["total_amount"]
                for item in invoice_balances
            ),
            "total_paid": sum(
                item["paid_amount"]
                for item in invoice_balances
            ),
            "total_outstanding": sum(
                item["outstanding_amount"]
                for item in invoice_balances
            )
        }
    }