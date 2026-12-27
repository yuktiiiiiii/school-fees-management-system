from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.student_charge import StudentCharge
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.routers.auth import get_current_user


router = APIRouter(
    prefix="/invoices",
    tags=["Invoice Synchronization"]
)


def check_staff(user):
    if user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Staff access required"
        )


@router.post("/{invoice_id}/sync-charges")
def sync_invoice_charges(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    check_staff(current_user)

    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id
    ).first()

    if not invoice:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found"
        )

    try:
        charges = db.query(StudentCharge).filter(
            StudentCharge.student_id == invoice.student_id,
            StudentCharge.academic_period_id == invoice.academic_period_id
        ).all()

        existing_charge_ids = {
            item.charge_id
            for item in db.query(InvoiceItem).filter(
                InvoiceItem.invoice_id == invoice.id
            ).all()
        }

        added_items = []
        added_amount = Decimal("0.00")

        for charge in charges:

            if charge.id in existing_charge_ids:
                continue

            if charge.source == "hostel":
                paid_amount = (
                    db.query(
                        db.query(PaymentAllocation)
                        .join(
                            Payment,
                            Payment.id == PaymentAllocation.payment_id
                        )
                        .filter(
                            PaymentAllocation.charge_id == charge.id,
                            Payment.status == "successful"
                        )
                        .exists()
                    ).scalar()
                )

                if paid_amount:
                    continue

            item = InvoiceItem(
                invoice_id=invoice.id,
                charge_id=charge.id,
                amount=charge.amount
            )

            db.add(item)

            added_items.append(charge.id)
            added_amount += Decimal(str(charge.amount))

        if added_items:
            invoice.total_amount = (
                Decimal(str(invoice.total_amount))
                + added_amount
            )

            if invoice.status == "paid":
                invoice.status = "partial"

        db.commit()
        db.refresh(invoice)

        return {
            "message": "Invoice synchronization completed",
            "invoice_id": invoice.id,
            "added_items": len(added_items),
            "added_charge_ids": added_items,
            "added_amount": str(added_amount),
            "updated_invoice_total": str(invoice.total_amount)
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Invoice synchronization failed"
        )