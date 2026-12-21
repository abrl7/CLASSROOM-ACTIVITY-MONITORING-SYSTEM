from fastapi import FastAPI,HTTPException
from pydantic import BaseModel, Field
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError,IntegrityError

import logging


from app.database import get_db
from app.models import Classroom
from app.schemas.classroom import ClassroomCreate, ClassroomRead

logger = logging.getLogger(__name__)

app = FastAPI(title="CAM System API")

DbSession = Annotated[Session, Depends(get_db)]

classrooms = []  # temporary, replaced by PostgreSQL later





@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/classrooms", response_model=list[ClassroomRead])
def list_classrooms(db: DbSession):
    return db.scalars(select(Classroom).order_by(Classroom.id)).all()

@app.post("/classrooms", response_model=ClassroomRead, status_code=201)
def create_classroom(data: ClassroomCreate, db: DbSession):
    try:
        classroom = Classroom(**data.model_dump())
        db.add(classroom)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Classroom already exists")
    
    db.refresh(classroom)
    return classroom

@app.get("/classrooms/{classroom_id}", response_model=ClassroomRead)
def get_classroom(classroom_id:int,db:DbSession):
    classroom=db.get(Classroom,classroom_id)
    if classroom is None:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return classroom

@app.get("/health/db")
def health_db(db: Annotated[Session, Depends(get_db)]):
    try:
        row = db.execute(text("SELECT current_user, current_database()")).one()
        return {"user": row[0], "database": row[1]}
    except OperationalError:
        logger.exception("Database check failed")
        raise HTTPException(status_code=503, detail="Database unavailable")