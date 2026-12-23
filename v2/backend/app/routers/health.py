from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError
from fastapi import Depends
from typing import Annotated
import logging

from app.database import get_db

logger = logging.getLogger(__name__)

router=APIRouter(prefix="/health", tags=["health"])

@router.get("git add .")
def health():
    return {"status": "ok"}

@router.get("/db")
def health_db(db: Annotated[Session, Depends(get_db)]):
    try:
        row = db.execute(text("SELECT current_user, current_database()")).one()
        return {"user": row[0], "database": row[1]}
    except OperationalError:
        logger.exception("Database check failed")
        raise HTTPException(status_code=503, detail="Database unavailable")