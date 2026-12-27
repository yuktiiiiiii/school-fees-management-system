from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.teacher import Teacher
from app.schemas.teacher_portal import TeacherAccountCreate
from app.routers.auth import get_admin, get_current_user
from app.security import hash_password

router = APIRouter(
    prefix="/teachers",
    tags=["Teacher Portal"]
)


@router.post("/accounts")
def create_teacher_account(
    account_data: TeacherAccountCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    existing_user = db.query(User).filter(
        (User.username == account_data.username) |
        (User.email == account_data.email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Username or email already exists"
        )

    existing_teacher = db.query(Teacher).filter(
        Teacher.employee_id == account_data.employee_id
    ).first()

    if existing_teacher:
        raise HTTPException(
            status_code=400,
            detail="Employee ID already exists"
        )

    teacher = Teacher(
        employee_id=account_data.employee_id,
        full_name=account_data.full_name,
        phone=account_data.phone,
        subject=account_data.subject,
        designation=account_data.designation
    )

    db.add(teacher)
    db.flush()

    user = User(
        username=account_data.username,
        email=account_data.email,
        hashed_password=hash_password(account_data.password),
        role="teacher",
        teacher_id=teacher.id
    )

    db.add(user)
    db.commit()
    db.refresh(teacher)
    db.refresh(user)

    return {
        "message": "Teacher account created successfully",
        "teacher_id": teacher.id,
        "employee_id": teacher.employee_id,
        "username": user.username,
        "role": user.role
    }


@router.get("/dashboard")
def teacher_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "teacher" or not current_user.teacher_id:
        raise HTTPException(
            status_code=403,
            detail="Teacher access required"
        )

    teacher = db.query(Teacher).filter(
        Teacher.id == current_user.teacher_id,
        Teacher.is_active == True
    ).first()

    if not teacher:
        raise HTTPException(
            status_code=404,
            detail="Teacher record not found or inactive"
        )

    return {
        "id": teacher.id,
        "employee_id": teacher.employee_id,
        "full_name": teacher.full_name,
        "phone": teacher.phone,
        "subject": teacher.subject,
        "designation": teacher.designation
    }
