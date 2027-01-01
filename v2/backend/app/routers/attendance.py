from fastapi import APIRouter, HTTPException
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError

from app.dependencies import CurrentUser, DbSession
from app.models import Attendance, Enrollment, Student
from app.routers.class_sessions import find_session
from app.schemas.attendance import AttendanceCreate, AttendanceRead

router = APIRouter(prefix="/sessions/{session_id}/attendance", tags=["attendance"])


@router.get("", response_model=list[AttendanceRead])
def list_attendance(session_id: int, db: DbSession, user: CurrentUser):
    session = find_session(session_id, db, user)
    query = (
        select(
            Student.id.label("student_id"),
            Student.name,
            Enrollment.roll_number,
            Attendance.first_seen_at,
        )
        .join(Enrollment, Enrollment.student_id == Student.id)
        .outerjoin(
            Attendance,
            and_(Attendance.student_id == Student.id, Attendance.session_id == session.id),
        )
        .where(Enrollment.classroom_id == session.classroom_id)
        .order_by(Enrollment.roll_number)
    )
    return db.execute(query).mappings().all()

@router.post("", response_model=AttendanceRead, status_code=201)
def make_attendance(session_id: int, data: AttendanceCreate, db: DbSession, user: CurrentUser):
    session = find_session(session_id, db, user)
    enrollment = (
        db.execute(
            select(Enrollment).where(
                and_(
                    Enrollment.student_id == data.student_id,
                    Enrollment.classroom_id == session.classroom_id,
                )
            )
        )
        .scalars()
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=404, detail="Student not enrolled in this classroom")

    attendance = Attendance(session_id=session.id, student_id=data.student_id)
    db.add(attendance)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Attendance already recorded for this student in this session")

    return (
        db.execute(
            select(
                Student.id.label("student_id"),
                Student.name,
                Enrollment.roll_number,
                Attendance.first_seen_at,
            )
            .join(Enrollment, Enrollment.student_id == Student.id)
            .join(Attendance, and_(Attendance.student_id == Student.id, Attendance.session_id == session.id))
            .where(Student.id == data.student_id, Enrollment.classroom_id == session.classroom_id)
        )
        .mappings()
        .first()
    )
    
@router.delete("/{student_id}",status_code=204)
def delete_attendance(session_id: int, student_id: int, db: DbSession, user: CurrentUser):
    session = find_session(session_id, db, user)
    attendance = (
        db.execute(
            select(Attendance).where(
                and_(Attendance.session_id == session.id, Attendance.student_id == student_id)
            )
        )
        .scalars()
        .first()
    )
    if not attendance:
        raise HTTPException(status_code=404, detail="Attendance record not found for this student in this session")

    db.delete(attendance)
    db.commit()
    