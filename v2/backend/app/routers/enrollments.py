from fastapi import APIRouter, HTTPException
from sqlalchemy import select,func
from sqlalchemy.exc import IntegrityError

from app.dependencies import CurrentUser, DbSession
from app.models import Enrollment, Student
from app.routers.classrooms import find_classroom
from app.routers.students import find_student
from app.schemas.enrollment import EnrolledStudentRead, EnrollmentCreate
from app.models.classroom import Classroom


router = APIRouter(prefix="/classrooms/{classroom_id}/students", tags=["enrollments"])


@router.post("", response_model=EnrolledStudentRead, status_code=201)
def enroll_student(classroom_id: int, data: EnrollmentCreate, db: DbSession, user: CurrentUser):
    classroom = find_classroom(classroom_id, db, user)
    student = find_student(data.student_id, db, user)
    
    #It's the race condition . With 39 enrolled, two requests could both count 39 and both add a student, giving 41. with_for_update() locks the classroom row, so the second request waits until the first commits, then counts 40.
    db.execute(select(Classroom.id).where(Classroom.id == classroom.id).with_for_update())
    enrolled = db.scalar(
    select(func.count()).select_from(Enrollment).where(Enrollment.classroom_id == classroom.id)
    )
    capacity = db.scalar(
    select(Classroom.capacity).where(Classroom.id == classroom.id).with_for_update()
    )
    if enrolled >= capacity:
        raise HTTPException(status_code=409, detail="Classroom is full")
    try:
        db.add(Enrollment(classroom_id=classroom.id, student_id=student.id, roll_number=data.roll_number))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Student or roll number already in this classroom")
    return EnrolledStudentRead(student_id=student.id, name=student.name, roll_number=data.roll_number)


@router.get("", response_model=list[EnrolledStudentRead])
def list_enrolled_students(classroom_id: int, db: DbSession, user: CurrentUser):
    classroom = find_classroom(classroom_id, db, user)
    query = (
        select(Student.id.label("student_id"), Student.name, Enrollment.roll_number)
        .join(Enrollment, Enrollment.student_id == Student.id)
        .where(Enrollment.classroom_id == classroom.id)
        .order_by(Enrollment.roll_number)
    )
    return db.execute(query).mappings().all()

@router.delete("/{student_id}", status_code=204)
def unenroll_student(classroom_id:int,student_id:int,db:DbSession,user:CurrentUser):
    classroom=find_classroom(classroom_id,db,user)
    student=find_student(student_id,db,user)
    enrollment=db.query(Enrollment).filter_by(classroom_id=classroom.id,student_id=student.id).first()
    if not enrollment:
        raise HTTPException(status_code=404,detail="Student not enrolled in this classroom")
    db.delete(enrollment)
    db.commit()
