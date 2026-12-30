import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth.models import TokenResponse, UserRegister
from api.auth.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from infrastructure.config import settings
from infrastructure.db.database import get_db
from infrastructure.db.models.user_model import UserModel
from infrastructure.logging import get_logger

router = APIRouter()
logger = get_logger("AuthAPI")


@router.post("/register", status_code=201)
def register(user: UserRegister, db: Session = Depends(get_db)):
    username = user.username.strip().lower()

    admin_users = settings.ADMIN_USERS
    if isinstance(admin_users, str):
        admin_users = [admin_users]
    admin_usernames = {
        str(admin).strip().lower() for admin in admin_users if str(admin).strip()
    }
    if username in admin_usernames:
        logger.warning("Intento de registro público para username reservado: %s", username)
        raise HTTPException(status_code=409, detail="El usuario no está disponible")

    if db.query(UserModel).filter(UserModel.username == username).first():
        raise HTTPException(status_code=409, detail="El usuario no está disponible")

    hashed = hash_password(user.password)
    new_user = UserModel(
        id=str(uuid.uuid4()),
        username=username,
        hashed_password=hashed,
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return {"message": "Usuario registrado correctamente"}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="El usuario no está disponible")
    except Exception:
        db.rollback()
        logger.exception("Error guardando usuario %s", username)
        raise HTTPException(status_code=500, detail="Error al guardar en base de datos")


@router.post("/login", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    username = form_data.username.strip().lower()
    password = form_data.password

    if not username or len(password) > 72:
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    db_user = db.query(UserModel).filter(UserModel.username == username).first()
    if not db_user or not verify_password(password, db_user.hashed_password):
        logger.info("Intento de login fallido para %s", username)
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    access_token = create_access_token({"sub": db_user.username})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.get("/me")
def me(current_user: str = Depends(get_current_user)):
    return {"username": current_user}
