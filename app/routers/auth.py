from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.user import User
from app.schemas.auth import UserCreate, LoginRequest
from app.security import hash_password

router = APIRouter(prefix="/auth", tags=["Authentication"])

ALLOWED_ROLES = {
    "admin", "accountant", "student",
    "parent", "alumni", "teacher"
}


def get_or_create_demo_user(db, username="Demo Admin", role="admin"):
    username = username.strip() or "Demo Admin"
    role = role.lower() if role.lower() in ALLOWED_ROLES else "admin"

    user = db.query(User).filter(User.username == username).first()

    if user:
        user.role = role
        user.is_active = True
        db.commit()
        db.refresh(user)
        return user

    email = f"demo_{username.lower().replace(' ', '_')}@fms.local"

    user = User(
        username=username,
        email=email,
        hashed_password=hash_password("demo"),
        role=role,
        is_active=True
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        user = db.query(User).filter(User.username == username).first()
        if user:
            user.role = role
            user.is_active = True
            db.commit()
            db.refresh(user)
            return user
        raise


def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
):
    username = request.headers.get("X-Demo-Username", "Demo Admin")
    role = request.headers.get("X-Demo-Role", "admin")
    return get_or_create_demo_user(db, username, role)


def get_admin(current_user: User = Depends(get_current_user)):
    return current_user


def get_staff(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/login")
def login_user(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    username = login_data.username.strip()
    role = login_data.selected_role.strip().lower()

    if not username or not login_data.password:
        raise HTTPException(
            status_code=400,
            detail="Username and password are required"
        )

    if role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=400,
            detail="Invalid role"
        )

    user = get_or_create_demo_user(db, username, role)

    return {
        "message": "Demo login successful",
        "username": user.username,
        "role": user.role
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    username = user_data.username.strip()
    email = user_data.email.strip().lower()
    role = user_data.role.strip().lower()

    if role not in {"admin", "accountant"}:
        raise HTTPException(status_code=400, detail="Invalid role")

    if db.query(User).filter(
        (User.username == username) | (User.email == email)
    ).first():
        raise HTTPException(status_code=409, detail="User already exists")

    user = User(
        username=username,
        email=email,
        hashed_password=hash_password(user_data.password),
        role=role,
        is_active=True
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "User registered successfully",
        "id": user.id,
        "username": user.username,
        "role": user.role
    }


@router.get("/me")
def get_current_user_details(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role,
        "is_active": current_user.is_active
    }