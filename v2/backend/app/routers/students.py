from fastapi import APIRouter,HTTPException
from sqlalchemy import select
from app.dependencies import DbSession,CurrentUser
from app.models import Student
from app.schemas.student import StudentRead, StudentUpdate,StudentCreate


router=APIRouter(
    prefix="/students",
    tags=["students"])

def find_student(student_id:int,db:DbSession,user:CurrentUser)->Student:
    query=select(Student).where(Student.id==student_id,Student.owner_id==user.id)
    student=db.scalars(query).first()
    if student is None:
        raise HTTPException(status_code=404,detail="Student not found")
    return student

@router.get("",response_model=list[StudentRead])
def list_students(db:DbSession,user:CurrentUser):
    query=select(Student).where(Student.owner_id==user.id).order_by(Student.id)
    return db.scalars(query).all()

@router.get("/{student_id}",response_model=StudentRead)
def get_student(student_id:int,db:DbSession,user:CurrentUser):
    student=find_student(student_id,db,user)
    return student

@router.delete("/{student_id}",status_code=204)
def delete_student(student_id:int,db:DbSession,user:CurrentUser):
    student=find_student(student_id,db,user)
    db.delete(student)
    db.commit()
    return None

@router.patch("/{student_id}",response_model=StudentRead)
def update_student(student_id:int,db:DbSession,user:CurrentUser,student_update:StudentUpdate):
    student=find_student(student_id,db,user)
    changes=student_update.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(student,key,value)
    db.add(student)
    
    db.commit()
    
    return student

@router.post("",status_code=201,response_model=StudentRead)
def create_student(student_create:StudentCreate,db:DbSession,user:CurrentUser):
    student=Student(**student_create.model_dump(),owner_id=user.id)
    db.add(student)
    
    db.commit()
    
    db.refresh(student)
    return student
