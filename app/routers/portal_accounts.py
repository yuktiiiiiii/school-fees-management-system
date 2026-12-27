from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.user import User
from app.models.students import Student
from app.schemas.portal_accounts import StudentPortalAccountCreate
from app.routers.auth import get_admin
from app.security import hash_password


router = APIRouter(
    prefix="/portal-accounts",
    tags=["Student and Alumni Accounts"]
)


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_portal_account(
    account_data: StudentPortalAccountCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    username = account_data.username.strip()
    email = account_data.email.strip().lower()
    role = account_data.role.strip().lower()

    if role not in ["student", "alumni"]:
        raise HTTPException(
            status_code=400,
            detail="Only student and alumni accounts can be created here"
        )

    student = db.query(Student).filter(
        Student.id == account_data.student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    student_status = (student.status or "").strip().lower()

    if role == "student" and student_status != "active":
        raise HTTPException(
            status_code=400,
            detail="Student account requires an Active student"
        )

    if role == "alumni" and student_status != "graduated":
        raise HTTPException(
            status_code=400,
            detail="Alumni account requires a Graduated student"
        )

    existing_user = db.query(User).filter(
        (User.username == username) |
        (User.email == email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Username or email already exists"
        )

    existing_link = db.query(User).filter(
        User.student_id == student.id,
        User.role.in_(["student", "alumni"])
    ).first()

    if existing_link:
        raise HTTPException(
            status_code=409,
            detail="This student already has a student or alumni portal account"
        )

    user = User(
        username=username,
        email=email,
        hashed_password=hash_password(account_data.password),
        role=role,
        student_id=student.id,
        is_active=True
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username, email, or student account already exists"
        )

    return {
        "message": "Portal account created successfully",
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "student_id": user.student_id
    }