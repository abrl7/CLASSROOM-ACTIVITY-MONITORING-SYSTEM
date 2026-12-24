from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import IntegrityError
from app.dependencies import DbSession
from app.models import User
from app.schemas.user import UserCreate, UserRead
from app.security import hash_password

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
    