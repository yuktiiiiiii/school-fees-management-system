from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sqlite3

from app.database import Base, engine, SessionLocal

from app.models.students import Student
from app.models.fee_head import FeeHead
from app.models.academic_period import AcademicPeriod
from app.models.student_charge import StudentCharge
from app.models.invoice import Invoice
from app.models.invoice_item import InvoiceItem
from app.models.payment import Payment
from app.models.payment_allocation import PaymentAllocation
from app.models.hostel import Hostel, HostelRoom, StudentHostelAllocation


ZERO = Decimal("0.00")

ACADEMIC_YEAR = "2026-27"

STUDENT_DATA = [
    ("Rahul Sharma", "10", "A"),
    ("Priya Verma", "9", "A"),
    ("Aman Singh", "8", "B"),
    ("Neha Gupta", "7", "A"),
    ("Arjun Rawat", "10", "B"),
    ("Ananya Joshi", "6", "A"),
    ("Karan Mehta", "11", "A"),
    ("Sneha Kapoor", "12", "B"),
    ("Rohit Chauhan", "8", "A"),
    ("Ishita Negi", "9", "B"),
    ("Aditya Kumar", "7", "B"),
    ("Meera Das", "6", "B"),
    ("Varun Malhotra", "11", "B"),
    ("Kavya Agarwal", "12", "A"),
    ("Dev Thakur", "10", "A"),
    ("Riya Saini", "9", "A"),
    ("Harsh Pandey", "8", "B"),
    ("Tanya Arora", "7", "A"),
    ("Mohit Bisht", "11", "A"),
    ("Pooja Mishra", "12", "B"),
]


PERIOD_DATA = [
    {
        "quarter": "Q1",
        "start": date(2026, 4, 1),
        "end": date(2026, 6, 30),
        "invoice_date": date(2026, 4, 1),
        "due_date": date(2026, 4, 30),
    },
    {
        "quarter": "Q2",
        "start": date(2026, 7, 1),
        "end": date(2026, 9, 30),
        "invoice_date": date(2026, 7, 1),
        "due_date": date(2026, 7, 31),
    },
    {
        "quarter": "Q3",
        "start": date(2026, 10, 1),
        "end": date(2026, 12, 31),
        "invoice_date": date(2026, 10, 1),
        "due_date": date(2027, 1, 15),
    },
    {
        "quarter": "Q4",
        "start": date(2027, 1, 1),
        "end": date(2027, 3, 31),
        "invoice_date": date(2027, 1, 1),
        "due_date": date(2027, 3, 15),
    },
]


def money(value):
    return Decimal(str(value or 0)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def create_backup():
    database_path = Path("fms.db")

    if not database_path.exists():
        print("Database file not found. A new database will be used.")
        return

    backup_name = (
        "fms_backup_before_seed_"
        + date.today().strftime("%Y%m%d")
        + ".db"
    )

    backup_path = Path(backup_name)

    if backup_path.exists():
        from datetime import datetime
        backup_path = Path(
            "fms_backup_before_seed_"
            + datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".db"
        )

    source = sqlite3.connect(str(database_path))
    destination = sqlite3.connect(str(backup_path))

    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()

    print(f"Database backup created: {backup_path}")


def get_or_create_student(db, index, student_data):
    name, class_name, section = student_data

    admission_no = f"DEMO2026-{index:03d}"

    student = db.query(Student).filter(
        Student.admission_no == admission_no
    ).first()

    if student:
        return student

    student = Student(
        admission_no=admission_no,
        full_name=name,
        class_name=class_name,
        section=section,
        guardian_name=f"{name.split()[0]} Guardian",
        phone=f"98{index:08d}",
        address="Dehradun, Uttarakhand",
        status="Active",
        is_active=True
    )

    db.add(student)
    db.flush()

    return student


def get_or_create_fee_head(
    db,
    name,
    amount,
    recurring,
    description
):
    head = db.query(FeeHead).filter(
        FeeHead.name == name
    ).first()

    if head:
        return head

    head = FeeHead(
        name=name,
        description=description,
        default_amount=money(amount),
        is_recurring=recurring,
        is_active=True
    )

    db.add(head)
    db.flush()

    return head


def get_or_create_period(db, data):
    period = db.query(AcademicPeriod).filter(
        AcademicPeriod.academic_year == ACADEMIC_YEAR,
        AcademicPeriod.quarter == data["quarter"]
    ).first()

    if period:
        return period

    period = AcademicPeriod(
        academic_year=ACADEMIC_YEAR,
        quarter=data["quarter"],
        start_date=data["start"],
        end_date=data["end"]
    )

    db.add(period)
    db.flush()

    return period


def get_or_create_hostel(db):
    hostel = db.query(Hostel).filter(
        Hostel.name == "Demo Residential Hostel"
    ).first()

    if not hostel:
        hostel = Hostel(
            name="Demo Residential Hostel",
            hostel_type="Co-ed",
            address="Dehradun, Uttarakhand",
            quarterly_fee=money(12000),
            is_active=True
        )

        db.add(hostel)
        db.flush()

    rooms = []

    for room_number in ["D-101", "D-102"]:
        room = db.query(HostelRoom).filter(
            HostelRoom.hostel_id == hostel.id,
            HostelRoom.room_number == room_number
        ).first()

        if not room:
            room = HostelRoom(
                hostel_id=hostel.id,
                room_number=room_number,
                floor="Ground Floor",
                capacity=4,
                is_active=True
            )

            db.add(room)
            db.flush()

        rooms.append(room)

    return hostel, rooms


def get_or_create_charge(
    db,
    student,
    fee_head,
    period,
    amount,
    due_date,
    description,
    optional=False,
    source="regular",
    source_reference_id=None
):
    charge = db.query(StudentCharge).filter(
        StudentCharge.student_id == student.id,
        StudentCharge.fee_head_id == fee_head.id,
        StudentCharge.academic_period_id == period.id,
        StudentCharge.source == source,
        StudentCharge.source_reference_id == source_reference_id
    ).first()

    if charge:
        return charge

    charge = StudentCharge(
        student_id=student.id,
        fee_head_id=fee_head.id,
        academic_period_id=period.id,
        description=description,
        amount=money(amount),
        due_date=due_date,
        is_optional=optional,
        source=source,
        source_reference_id=source_reference_id
    )

    db.add(charge)
    db.flush()

    return charge


def create_invoice_and_items(
    db,
    student,
    period,
    period_data,
    student_index,
    charges,
    quarter_index
):
    invoice_number = (
        f"DEMO-INV-{ACADEMIC_YEAR}-"
        f"{period_data['quarter']}-{student_index:03d}"
    )

    existing = db.query(Invoice).filter(
        Invoice.invoice_number == invoice_number
    ).first()

    if existing:
        return existing

    existing_student_invoice = db.query(Invoice).filter(
        Invoice.student_id == student.id,
        Invoice.academic_period_id == period.id
    ).first()

    if existing_student_invoice:
        return None

    total = sum(
        (money(charge.amount) for charge in charges),
        ZERO
    )

    if total <= ZERO:
        return None

    invoice = Invoice(
        invoice_number=invoice_number,
        student_id=student.id,
        academic_period_id=period.id,
        invoice_date=period_data["invoice_date"],
        due_date=period_data["due_date"],
        total_amount=total,
        status="unpaid"
    )

    db.add(invoice)
    db.flush()

    items = []

    for charge in charges:
        item = InvoiceItem(
            invoice_id=invoice.id,
            charge_id=charge.id,
            amount=money(charge.amount)
        )

        db.add(item)
        db.flush()

        items.append((item, charge))

    return invoice, items


def create_demo_payment(
    db,
    student,
    invoice,
    items,
    student_index,
    quarter_index
):
    payment_mode = (
        student_index + quarter_index
    ) % 4

    if payment_mode == 2:
        invoice.status = "unpaid"
        return

    total = money(invoice.total_amount)

    if payment_mode == 1:
        payment_amount = money(total * Decimal("0.40"))
    else:
        payment_amount = total

    if payment_amount <= ZERO:
        return

    quarter = ["Q1", "Q2", "Q3"][quarter_index - 1]

    receipt_number = (
        f"DEMO-REC-{student_index:03d}-{quarter}"
    )

    existing_payment = db.query(Payment).filter(
        Payment.receipt_number == receipt_number
    ).first()

    if existing_payment:
        return

    payment_date = (
        invoice.invoice_date + timedelta(days=10)
    )

    if payment_date > date.today():
        payment_date = date.today()

    payment = Payment(
        receipt_number=receipt_number,
        student_id=student.id,
        amount=payment_amount,
        payment_date=payment_date,
        payment_method=[
            "UPI",
            "Cash",
            "Bank Transfer",
            "Card"
        ][student_index % 4],
        reference_number=f"DEMO-TXN-{student_index:03d}-{quarter}",
        status="successful"
    )

    db.add(payment)
    db.flush()

    remaining = payment_amount

    for item, charge in items:
        if remaining <= ZERO:
            break

        item_amount = money(item.amount)

        allocated = min(
            remaining,
            item_amount
        )

        if allocated <= ZERO:
            continue

        allocation = PaymentAllocation(
            payment_id=payment.id,
            charge_id=charge.id,
            invoice_item_id=item.id,
            allocated_amount=allocated
        )

        db.add(allocation)

        remaining -= allocated

    if remaining > ZERO:
        raise ValueError(
            f"Payment allocation mismatch for {receipt_number}"
        )

    invoice.status = (
        "paid"
        if payment_amount == total
        else "partial"
    )


def seed_data():
    Base.metadata.create_all(bind=engine)

    create_backup()

    db = SessionLocal()

    try:
        print("\nStarting demo data creation...\n")

        students = []

        for index, data in enumerate(STUDENT_DATA, start=1):
            student = get_or_create_student(
                db,
                index,
                data
            )
            students.append(student)

        print(f"Students ready: {len(students)}")

        tuition = get_or_create_fee_head(
            db,
            "Tuition Fee",
            25000,
            True,
            "Quarterly tuition fee"
        )

        transport = get_or_create_fee_head(
            db,
            "Transport Fee",
            6000,
            True,
            "Quarterly transport fee"
        )

        examination = get_or_create_fee_head(
            db,
            "Examination Fee",
            2000,
            True,
            "Quarterly examination fee"
        )

        picnic = get_or_create_fee_head(
            db,
            "Picnic Fee - Demo",
            1500,
            False,
            "Optional picnic charge"
        )

        hostel_fee = get_or_create_fee_head(
            db,
            "Hostel Fee",
            12000,
            False,
            "Quarterly hostel fee"
        )

        fee_heads = [
            tuition,
            transport,
            examination,
            picnic,
            hostel_fee
        ]

        print(f"Fee heads ready: {len(fee_heads)}")

        periods = {}

        for data in PERIOD_DATA:
            periods[data["quarter"]] = get_or_create_period(
                db,
                data
            )

        print("Academic periods Q1-Q4 ready.")

        hostel, rooms = get_or_create_hostel(db)

        hostel_students = students[:4]

        allocations = {}

        for index, student in enumerate(hostel_students):
            existing = db.query(
                StudentHostelAllocation
            ).filter(
                StudentHostelAllocation.student_id == student.id,
                StudentHostelAllocation.is_active == True
            ).first()

            if existing:
                allocations[student.id] = existing
                continue

            room = rooms[index // 2]

            allocation = StudentHostelAllocation(
                student_id=student.id,
                room_id=room.id,
                allocated_on=date(2026, 10, 1),
                is_active=True
            )

            db.add(allocation)
            db.flush()

            allocations[student.id] = allocation

        print("Hostel and student allocations ready.")

        generated_invoices = 0
        generated_payments = 0
        generated_charges = 0

        for quarter_index, period_data in enumerate(
            PERIOD_DATA[:3],
            start=1
        ):
            quarter = period_data["quarter"]
            period = periods[quarter]

            for student_index, student in enumerate(
                students,
                start=1
            ):
                charges = []

                regular_heads = [
                    tuition,
                    transport,
                    examination
                ]

                for head in regular_heads:
                    charge = get_or_create_charge(
                        db=db,
                        student=student,
                        fee_head=head,
                        period=period,
                        amount=head.default_amount,
                        due_date=period_data["due_date"],
                        description=head.name
                    )

                    charges.append(charge)

                if quarter == "Q2" and student_index % 4 == 0:
                    picnic_charge = get_or_create_charge(
                        db=db,
                        student=student,
                        fee_head=picnic,
                        period=period,
                        amount=picnic.default_amount,
                        due_date=period_data["due_date"],
                        description="School Picnic",
                        optional=True,
                        source="optional"
                    )

                    charges.append(picnic_charge)

                if (
                    quarter == "Q3"
                    and student.id in allocations
                ):
                    allocation = allocations[student.id]

                    hostel_charge = get_or_create_charge(
                        db=db,
                        student=student,
                        fee_head=hostel_fee,
                        period=period,
                        amount=hostel.quarterly_fee,
                        due_date=period_data["due_date"],
                        description="Hostel Fee - Demo Residential Hostel",
                        source="hostel",
                        source_reference_id=allocation.id
                    )

                    charges.append(hostel_charge)

                result = create_invoice_and_items(
                    db=db,
                    student=student,
                    period=period,
                    period_data=period_data,
                    student_index=student_index,
                    charges=charges,
                    quarter_index=quarter_index
                )

                if not result:
                    continue

                invoice, items = result

                generated_invoices += 1

                create_demo_payment(
                    db=db,
                    student=student,
                    invoice=invoice,
                    items=items,
                    student_index=student_index,
                    quarter_index=quarter_index
                )

        db.flush()

        generated_charges = db.query(StudentCharge).filter(
            StudentCharge.source.in_(
                ["regular", "optional", "hostel"]
            )
        ).count()

        generated_payments = db.query(Payment).filter(
            Payment.receipt_number.like("DEMO-REC-%")
        ).count()

        db.commit()

        print("\n===================================")
        print("DEMO DATA CREATED SUCCESSFULLY")
        print("===================================")
        print(f"Students: {len(students)}")
        print(f"Academic periods: {len(periods)}")
        print(f"Fee heads: {len(fee_heads)}")
        print(f"Invoices created in this run: {generated_invoices}")
        print(f"Demo charges in database: {generated_charges}")
        print(f"Demo payments in database: {generated_payments}")
        print(f"Hostel allocations: {len(allocations)}")
        print("Receipts: Linked to successful demo payments")
        print("===================================\n")

    except Exception as error:
        db.rollback()
        print("\nERROR: Demo data creation failed.")
        print(str(error))
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_data()