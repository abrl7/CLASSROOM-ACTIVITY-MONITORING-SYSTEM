from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.dependencies import DbSession
from app.models import Classroom
from app.schemas.classroom import ClassroomCreate, ClassroomRead, ClassroomUpdate

router = APIRouter(prefix="/classrooms", tags=["classrooms"])

def find_classroom(classroom_id,db):#get classroom from database, return 404 if not found
    classroom=db.get(Classroom,classroom_id)
    if classroom is None:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return classroom

@router.get("", response_model=list[ClassroomRead])
def list_classrooms(db: DbSession):
    return db.scalars(select(Classroom).order_by(Classroom.id)).all()

@router.get("/{classroom_id}", response_model=ClassroomRead)
def get_classroom(classroom_id:int,db:DbSession):
    classroom=find_classroom(classroom_id,db)
    return classroom

@router.post("", response_model=ClassroomRead, status_code=201)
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

@router.patch("/{classroom_id}",response_model=ClassroomRead)
def update_classroom(classroom_id:int,data:ClassroomUpdate,db:DbSession):
    classroom=find_classroom(classroom_id,db)
    
    changes=data.model_dump(exclude_unset=True)# exclude_unset=True, user ley edit garna khojeko matra change hunxa, aru chai j xa tei rahanxa, yo navako vaye null janxa aru value
    for key,value in changes.items():
        setattr(classroom,key,value)
    
    try:
        db.add(classroom)
        db.commit()
        
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Classroom already exists")
    

    db.refresh(classroom)
    return classroom

@router.delete("/{classroom_id}",status_code=204)
def delete_classroom(classroom_id:int,db:DbSession):
   classroom=find_classroom(classroom_id,db)
   db.delete(classroom)
   db.commit()
   return
    
