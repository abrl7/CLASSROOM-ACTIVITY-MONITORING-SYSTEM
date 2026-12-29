from fastapi import APIRouter, HTTPException,Response
from sqlalchemy.exc import IntegrityError
from app.dependencies import CurrentUser, DbSession
from app.models import User
from app.schemas.user import UserCreate, UserRead, UserLogin
from app.security import hash_password,verify_password,create_access_token
from app.config import settings
from sqlalchemy import select


router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register",status_code=201,response_model=UserRead)
def register_user(user:UserCreate,db:DbSession):
    # Create new user
    try:
        new_user = User(name=user.name,email=user.email, password_hash=hash_password(user.password))
        db.add(new_user)
        db.commit()
       
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="email already exists")
    
    db.refresh(new_user)
    return new_user

@router.post("/login", response_model=UserRead)
def login(data: UserLogin, response: Response, db: DbSession):
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    response.set_cookie(
        key="access_token",
        value=create_access_token(user.id),
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.access_token_minutes * 60,
    )
    return user
    
    
@router.get("/me",response_model=UserRead)
def read_current_user(user:CurrentUser):
    return user 

@router.post("/logout",status_code=204)
def logout(response: Response):
    response.delete_cookie(key="access_token")
    
    