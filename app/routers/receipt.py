from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from io import BytesIO
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.database import get_db
from app.routers.auth import get_current_user
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.student_charge import StudentCharge
from app.models.students import Student
from app.models.fee_head import FeeHead


router = APIRouter(
    prefix="/receipts",
    tags=["Receipts"]
)


def get_staff(current_user=Depends(get_current_user)):
    if current_user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Access denied"
        )

    return current_user


def money(value):
    return Decimal(str(value or 0))


@router.get("/{payment_id}/pdf")
def generate_receipt(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_staff)
):
    payment = db.query(Payment).filter(
        Payment.id == payment_id
    ).first()

    if not payment:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    if payment.status != "successful":
        raise HTTPException(
            status_code=400,
            detail="Receipt is available only for successful payments"
        )

    student = db.query(Student).filter(
        Student.id == payment.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student record not found"
        )

    allocations = db.query(
        PaymentAllocation,
        StudentCharge,
        FeeHead
    ).join(
        StudentCharge,
        StudentCharge.id == PaymentAllocation.charge_id
    ).outerjoin(
        FeeHead,
        FeeHead.id == StudentCharge.fee_head_id
    ).filter(
        PaymentAllocation.payment_id == payment.id
    ).order_by(
        PaymentAllocation.id
    ).all()

    if not allocations:
        raise HTTPException(
            status_code=404,
            detail="No payment allocation details found"
        )

    allocated_total = sum(
        (
            money(allocation.allocated_amount)
            for allocation, charge, fee_head in allocations
        ),
        Decimal("0.00")
    )

    if allocated_total != money(payment.amount):
        raise HTTPException(
            status_code=409,
            detail="Payment allocation total does not match payment amount"
        )

    buffer = BytesIO()

    pdf = canvas.Canvas(
        buffer,
        pagesize=A4
    )

    page_width, page_height = A4

    pdf.setTitle(
        f"Receipt {payment.receipt_number}"
    )

    def draw_header():
        pdf.setFont("Helvetica-Bold", 19)
        pdf.drawCentredString(
            page_width / 2,
            page_height - 50,
            "FMS - FEES MANAGEMENT SYSTEM"
        )

        pdf.setFont("Helvetica-Bold", 15)
        pdf.drawCentredString(
            page_width / 2,
            page_height - 82,
            "PAYMENT RECEIPT"
        )

        pdf.line(
            50,
            page_height - 100,
            page_width - 50,
            page_height - 100
        )

    def draw_footer():
        pdf.setFont("Helvetica", 9)
        pdf.drawCentredString(
            page_width / 2,
            35,
            "This is a computer-generated payment receipt."
        )

    draw_header()

    y = page_height - 130

    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(50, y, "Receipt Details")

    y -= 25

    pdf.setFont("Helvetica", 10)

    details = [
        ("Receipt Number", payment.receipt_number),
        ("Payment Date", str(payment.payment_date)),
        ("Student Name", student.full_name),
        ("Admission Number", student.admission_no),
        (
            "Class",
            f"{student.class_name} - {student.section}"
        ),
        ("Payment Method", payment.payment_method),
        ("Reference Number", payment.reference_number or "N/A")
    ]

    for label, value in details:
        pdf.drawString(
            50,
            y,
            f"{label}: {value}"
        )
        y -= 20

    y -= 15

    pdf.line(
        50,
        y,
        page_width - 50,
        y
    )

    y -= 25

    def draw_table_header():
        pdf.setFont("Helvetica-Bold", 10)

        pdf.drawString(
            50,
            y,
            "Fee Description"
        )

        pdf.drawRightString(
            page_width - 50,
            y,
            "Amount (INR)"
        )

        pdf.line(
            50,
            y - 8,
            page_width - 50,
            y - 8
        )

    draw_table_header()

    y -= 30

    pdf.setFont("Helvetica", 9)

    for allocation, charge, fee_head in allocations:

        if y < 100:
            draw_footer()
            pdf.showPage()
            draw_header()

            y = page_height - 135

            pdf.setFont("Helvetica-Bold", 10)
            pdf.drawString(
                50,
                y,
                "Fee Description"
            )

            pdf.drawRightString(
                page_width - 50,
                y,
                "Amount (INR)"
            )

            pdf.line(
                50,
                y - 8,
                page_width - 50,
                y - 8
            )

            y -= 30

            pdf.setFont("Helvetica", 9)

        description = (
            fee_head.name
            if fee_head
            else charge.description or "Fee Charge"
        )

        pdf.drawString(
            50,
            y,
            str(description)[:65]
        )

        pdf.drawRightString(
            page_width - 50,
            y,
            f"Rs. {money(allocation.allocated_amount):,.2f}"
        )

        y -= 22

    y -= 5

    pdf.line(
        50,
        y,
        page_width - 50,
        y
    )

    y -= 30

    pdf.setFont("Helvetica-Bold", 12)

    pdf.drawString(
        50,
        y,
        "Total Paid:"
    )

    pdf.drawRightString(
        page_width - 50,
        y,
        f"Rs. {money(payment.amount):,.2f}"
    )

    y -= 55

    if y < 65:
        draw_footer()
        pdf.showPage()
        draw_header()
        y = page_height - 140

    pdf.setFont("Helvetica", 10)

    pdf.drawCentredString(
        page_width / 2,
        y,
        "Thank you for your payment!"
    )

    draw_footer()

    pdf.save()

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{payment.receipt_number}.pdf"'
            )
        }
    )