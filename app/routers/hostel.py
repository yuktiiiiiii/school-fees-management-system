from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.database import get_db
from app.models.user import User
from app.models.students import Student
from app.models.hostel import Hostel, HostelRoom, StudentHostelAllocation
from app.models.student_charge import StudentCharge
from app.models.fee_head import FeeHead
from app.models.academic_period import AcademicPeriod
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem

from app.schemas.hostel import (
    HostelCreate,
    HostelResponse,
    HostelRoomCreate,
    HostelRoomResponse,
    HostelAllocationCreate,
    HostelAllocationResponse,
    HostelFeeGenerate
)

from app.routers.auth import get_admin


router = APIRouter(prefix="/hostels", tags=["Hostel Management"])


@router.post("/", response_model=HostelResponse)
def create_hostel(
    hostel_data: HostelCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    existing = db.query(Hostel).filter(
        Hostel.name == hostel_data.name
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Hostel already exists"
        )

    if hostel_data.quarterly_fee < 0:
        raise HTTPException(
            status_code=400,
            detail="Quarterly fee cannot be negative"
        )

    hostel = Hostel(**hostel_data.model_dump())

    db.add(hostel)
    db.commit()
    db.refresh(hostel)

    return hostel


@router.get("/", response_model=list[HostelResponse])
def get_hostels(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    return db.query(Hostel).all()


@router.post("/rooms", response_model=HostelRoomResponse)
def create_room(
    room_data: HostelRoomCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    hostel = db.query(Hostel).filter(
        Hostel.id == room_data.hostel_id,
        Hostel.is_active == True
    ).first()

    if not hostel:
        raise HTTPException(
            status_code=404,
            detail="Active hostel not found"
        )

    if room_data.capacity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Room capacity must be greater than zero"
        )

    existing = db.query(HostelRoom).filter(
        HostelRoom.hostel_id == room_data.hostel_id,
        HostelRoom.room_number == room_data.room_number
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Room already exists"
        )

    room = HostelRoom(**room_data.model_dump())

    db.add(room)
    db.commit()
    db.refresh(room)

    return room


@router.get("/rooms", response_model=list[HostelRoomResponse])
def get_rooms(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    return db.query(HostelRoom).all()


@router.post(
    "/allocations",
    response_model=HostelAllocationResponse
)
def allocate_student(
    allocation_data: HostelAllocationCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    student = db.query(Student).filter(
        Student.id == allocation_data.student_id,
        Student.is_active == True
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Active student not found"
        )

    room = db.query(HostelRoom).filter(
        HostelRoom.id == allocation_data.room_id,
        HostelRoom.is_active == True
    ).first()

    if not room:
        raise HTTPException(
            status_code=404,
            detail="Active room not found"
        )

    if allocation_data.allocated_on > date.today():
        raise HTTPException(
            status_code=400,
            detail="Allocation date cannot be in the future"
        )

    existing_allocation = db.query(
        StudentHostelAllocation
    ).filter(
        StudentHostelAllocation.student_id == student.id,
        StudentHostelAllocation.is_active == True
    ).first()

    if existing_allocation:
        raise HTTPException(
            status_code=400,
            detail="Student already has an active hostel allocation"
        )

    occupied = db.query(
        func.count(StudentHostelAllocation.id)
    ).filter(
        StudentHostelAllocation.room_id == room.id,
        StudentHostelAllocation.is_active == True
    ).scalar()

    if occupied >= room.capacity:
        raise HTTPException(
            status_code=400,
            detail="Room is full"
        )

    allocation = StudentHostelAllocation(
        **allocation_data.model_dump()
    )

    db.add(allocation)
    db.commit()
    db.refresh(allocation)

    return allocation


@router.get(
    "/allocations",
    response_model=list[HostelAllocationResponse]
)
def get_allocations(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    return db.query(StudentHostelAllocation).all()


@router.patch("/allocations/{allocation_id}/vacate")
def vacate_student(
    allocation_id: int,
    vacated_on: date,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    allocation = db.query(
        StudentHostelAllocation
    ).filter(
        StudentHostelAllocation.id == allocation_id,
        StudentHostelAllocation.is_active == True
    ).first()

    if not allocation:
        raise HTTPException(
            status_code=404,
            detail="Active allocation not found"
        )

    if vacated_on < allocation.allocated_on:
        raise HTTPException(
            status_code=400,
            detail="Vacating date cannot be before allocation date"
        )

    if vacated_on > date.today():
        raise HTTPException(
            status_code=400,
            detail="Vacating date cannot be in the future"
        )

    allocation.vacated_on = vacated_on
    allocation.is_active = False

    db.commit()

    return {
        "message": "Student hostel allocation ended successfully"
    }


@router.post("/generate-fees")
def generate_hostel_fees(
    fee_data: HostelFeeGenerate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.id == fee_data.academic_period_id
    ).first()

    if not period:
        raise HTTPException(
            status_code=404,
            detail="Academic period not found"
        )

    if period.end_date < period.start_date:
        raise HTTPException(
            status_code=400,
            detail="Invalid academic period dates"
        )

    fee_head = db.query(FeeHead).filter(
        FeeHead.id == fee_data.fee_head_id,
        FeeHead.is_active == True
    ).first()

    if not fee_head:
        raise HTTPException(
            status_code=404,
            detail="Active fee head not found"
        )

    allocations = db.query(
        StudentHostelAllocation
    ).filter(
        StudentHostelAllocation.allocated_on <= period.end_date,
        or_(
            StudentHostelAllocation.vacated_on.is_(None),
            StudentHostelAllocation.vacated_on >= period.start_date
        )
    ).all()

    generated = []
    skipped = []

    total_period_days = (
        period.end_date - period.start_date
    ).days + 1

    try:
        for allocation in allocations:

            allocation_end = (
                allocation.vacated_on or period.end_date
            )

            overlap_start = max(
                allocation.allocated_on,
                period.start_date
            )

            overlap_end = min(
                allocation_end,
                period.end_date
            )

            if overlap_start > overlap_end:
                continue

            existing_charge = db.query(
                StudentCharge
            ).filter(
                StudentCharge.student_id == allocation.student_id,
                StudentCharge.academic_period_id == period.id,
                StudentCharge.source == "hostel",
                StudentCharge.source_reference_id == allocation.id
            ).first()

            if existing_charge:
                skipped.append({
                    "student_id": allocation.student_id,
                    "reason": "Hostel fee already generated"
                })
                continue

            room = db.query(HostelRoom).filter(
                HostelRoom.id == allocation.room_id
            ).first()

            if not room:
                continue

            hostel = db.query(Hostel).filter(
                Hostel.id == room.hostel_id
            ).first()

            if not hostel or not hostel.is_active:
                continue

            quarterly_fee = Decimal(
                str(hostel.quarterly_fee)
            )

            if quarterly_fee <= 0:
                continue

            occupied_days = (
                overlap_end - overlap_start
            ).days + 1

            amount = (
                quarterly_fee
                * Decimal(occupied_days)
                / Decimal(total_period_days)
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

            if amount <= 0:
                continue

            charge = StudentCharge(
                student_id=allocation.student_id,
                fee_head_id=fee_head.id,
                academic_period_id=period.id,
                description=f"Hostel Fee - {hostel.name}",
                amount=amount,
                due_date=fee_data.due_date,
                is_optional=False,
                source="hostel",
                source_reference_id=allocation.id
            )

            db.add(charge)
            db.flush()

            invoice = db.query(Invoice).filter(
                Invoice.student_id == allocation.student_id,
                Invoice.academic_period_id == period.id
            ).first()

            invoice_updated = False

            if invoice:
                existing_item = db.query(InvoiceItem).filter(
                    InvoiceItem.invoice_id == invoice.id,
                    InvoiceItem.charge_id == charge.id
                ).first()

                if not existing_item:
                    invoice_item = InvoiceItem(
                        invoice_id=invoice.id,
                        charge_id=charge.id,
                        amount=amount
                    )

                    db.add(invoice_item)

                    invoice.total_amount = (
                        Decimal(str(invoice.total_amount)) + amount
                    )

                    if invoice.status == "paid":
                        invoice.status = "partial"

                    invoice_updated = True

            generated.append({
                "student_id": allocation.student_id,
                "hostel": hostel.name,
                "room_number": room.room_number,
                "amount": float(amount),
                "occupied_days": occupied_days,
                "invoice_updated": invoice_updated
            })

        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Hostel fee generation failed. No charges were committed."
        )

    return {
        "message": "Hostel fee generation completed",
        "academic_period": period.quarter,
        "generated_count": len(generated),
        "skipped_count": len(skipped),
        "generated_charges": generated,
        "skipped_students": skipped
    }