from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.students import Student
from app.models.user import User
from app.schemas.student import (
    StudentCreate,
    StudentUpdate,
    StudentStatusUpdate,
    StudentResponse
)
from app.routers.auth import get_current_user, get_admin


router = APIRouter(
    prefix="/students",
    tags=["Student Management"]
)


def get_staff(current_user: User = Depends(get_current_user)):
    if current_user.role not in ["admin", "accountant"]:
        raise HTTPException(
            status_code=403,
            detail="Staff access required"
        )
    return current_user


@router.post("/", response_model=StudentResponse)
def create_student(
    student: StudentCreate,
    db: Session = Depends(get_db),
    staff: User = Depends(get_staff)
):
    new_student = Student(**student.model_dump())

    db.add(new_student)

    try:
        db.commit()
        db.refresh(new_student)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Admission number already exists"
        )

    return new_student


@router.get("/", response_model=List[StudentResponse])
def get_all_students(
    db: Session = Depends(get_db),
    staff: User = Depends(get_staff)
):
    return db.query(Student).order_by(Student.id.desc()).all()


@router.get("/search/{admission_no}", response_model=StudentResponse)
def search_student(
    admission_no: str,
    db: Session = Depends(get_db),
    staff: User = Depends(get_staff)
):
    student = db.query(Student).filter(
        Student.admission_no == admission_no
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    return student


@router.put("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    updated_data: StudentUpdate,
    db: Session = Depends(get_db),
    staff: User = Depends(get_staff)
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    data = updated_data.model_dump(exclude_unset=True)

    for key, value in data.items():
        setattr(student, key, value)

    db.commit()
    db.refresh(student)

    return student


@router.patch("/{student_id}/status", response_model=StudentResponse)
def update_student_status(
    student_id: int,
    status_data: StudentStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    student.status = status_data.status
    student.is_active = status_data.status == "Active"

    db.commit()
    db.refresh(student)

    return student


@router.delete("/{student_id}")
def deactivate_student(
    student_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin)
):
    student = db.query(Student).filter(
        Student.id == student_id
    ).first()

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    student.status = "Archived"
    student.is_active = False

    db.commit()

    return {
        "message": "Student archived successfully"
    }