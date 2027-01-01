from fastapi import APIRouter, HTTPException
from sqlalchemy import select,func
from sqlalchemy.exc import IntegrityError

from app.dependencies import CurrentUser, DbSession
from app.models import Classroom,Enrollment,ClassSession
from app.schemas.classroom import ClassroomCreate, ClassroomRead, ClassroomUpdate

router = APIRouter(prefix="/classrooms", tags=["classrooms"])

def find_classroom(classroom_id: int, db: DbSession, user: CurrentUser) -> Classroom:  # get classroom from database, return 404 if not found and also check if the classroom belongs to the user
    query = select(Classroom).where(Classroom.id == classroom_id, Classroom.owner_id == user.id)
    classroom = db.scalars(query).first()
    if classroom is None:
        raise HTTPException(status_code=404, detail="Classroom not found")
    return classroom

@router.get("", response_model=list[ClassroomRead])
def list_classrooms(db: DbSession, user: CurrentUser):
    query = select(Classroom).where(Classroom.owner_id == user.id).order_by(Classroom.id)
    return db.scalars(query).all()

@router.get("/{classroom_id}", response_model=ClassroomRead)
def get_classroom(classroom_id:int,db:DbSession, user: CurrentUser):
    classroom=find_classroom(classroom_id,db,user)
    return classroom

@router.post("", response_model=ClassroomRead, status_code=201)
def create_classroom(data: ClassroomCreate, db: DbSession, user: CurrentUser):
    try:
        classroom = Classroom(**data.model_dump(), owner_id=user.id)
        db.add(classroom)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Classroom already exists")
    
    db.refresh(classroom)
    return classroom

@router.patch("/{classroom_id}",response_model=ClassroomRead)
def update_classroom(classroom_id:int,data:ClassroomUpdate,db:DbSession, user: CurrentUser):
    classroom=find_classroom(classroom_id,db,user)
    
    changes=data.model_dump(exclude_unset=True)# exclude_unset=True, user ley edit garna khojeko matra change hunxa, aru chai j xa tei rahanxa, yo navako vaye null janxa aru value
    
    if "capacity" in changes:#enrolled students vanda thorai capacity set garna khojeko vaye 409 error aauxa
        db.execute(select(Classroom.id).where(Classroom.id == classroom.id).with_for_update())
        enrolled = db.scalar(
        select(func.count()).select_from(Enrollment).where(Enrollment.classroom_id == classroom.id)
    )
        if changes["capacity"] < enrolled:
            raise HTTPException(status_code=409, detail=f"Classroom already has {enrolled} students")
        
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
def delete_classroom(classroom_id:int,db:DbSession, user: CurrentUser):
   classroom=find_classroom(classroom_id,db,user)
   query=select(ClassSession).where(ClassSession.classroom_id==classroom.id)
   session=db.scalars(query).first()
   if session:
       raise HTTPException(status_code=409, detail="Cannot delete classroom with existing sessions")
   try:
        db.delete(classroom)
        db.commit()
   except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete classroom")
   return
    
