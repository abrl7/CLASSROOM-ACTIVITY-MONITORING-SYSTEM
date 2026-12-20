from fastapi import FastAPI,HTTPException
from pydantic import BaseModel, Field
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError

import logging


from app.database import get_db

logger = logging.getLogger(__name__)

app = FastAPI(title="CAM System API")

classrooms = []  # temporary, replaced by PostgreSQL later


class ClassroomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    capacity: int = Field(gt=0)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/classrooms")
def list_classrooms():
    return classrooms

@app.get("/classrooms/{classroom_id}")
def get_classroom(classroom_id: int):
    for classroom in classrooms:
        if classroom["id"] == classroom_id:
            return classroom
    raise HTTPException(status_code=404, detail="Classroom not found")


@app.post("/classrooms", status_code=201)
def create_classroom(data: ClassroomCreate):
    classroom = {"id": len(classrooms) + 1, **data.model_dump()}
    classrooms.append(classroom)
    return classroom

@app.get("/health/db")
def health_db(db: Annotated[Session, Depends(get_db)]):
    try:
        row = db.execute(text("SELECT current_user, current_database()")).one()
        return {"user": row[0], "database": row[1]}
    except OperationalError:
        logger.exception("Database check failed")
        raise HTTPException(status_code=503, detail="Database unavailable")