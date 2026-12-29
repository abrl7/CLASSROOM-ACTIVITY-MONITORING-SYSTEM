from typing import Annotated

from fastapi import Depends,Cookie, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import read_access_token

DbSession = Annotated[Session, Depends(get_db)]

def get_current_user(
    db: DbSession, access_token: Annotated[str | None, Cookie()] = None
) -> User:
    user_id = read_access_token(access_token) if access_token else None #python ko ternary condition
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    return user

CurrentUser = Annotated[User, Depends(get_current_user)]