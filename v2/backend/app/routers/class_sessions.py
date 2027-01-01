from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencies import CurrentUser, DbSession
from app.models import Classroom, ClassSession
from app.routers.classrooms import find_classroom
from app.schemas.class_session import ClassSessionCreate, ClassSessionRead

router = APIRouter(tags=["sessions"])


def find_session(session_id: int, db: DbSession, user: CurrentUser) -> ClassSession:
    query = (
        select(ClassSession)
        .join(Classroom, Classroom.id == ClassSession.classroom_id)
        .where(ClassSession.id == session_id, Classroom.owner_id == user.id)
    )
    session = db.scalar(query)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.post("/sessions/{session_id}/end", response_model=ClassSessionRead)
def end_session(session_id: int, db: DbSession, user: CurrentUser):
    session = find_session(session_id, db, user)
    if session.ended_at is not None:
        raise HTTPException(status_code=409, detail="Session has already ended")
    session.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)
    return session

@router.post("/classrooms/{classroom_id}/sessions", response_model=ClassSessionRead,status_code=201)
def create_session(classroom_id: int, session_data: ClassSessionCreate, db: DbSession, user: CurrentUser):
    classroom = find_classroom(classroom_id, db, user)
    new_session = ClassSession(
        classroom_id=classroom.id,
        title=session_data.title,
        started_at=datetime.now(timezone.utc),
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return new_session

@router.get("/classrooms/{classroom_id}/sessions", response_model=list[ClassSessionRead])
def list_sessions(classroom_id: int, db: DbSession, user: CurrentUser):
    classroom = find_classroom(classroom_id, db, user)
    query = select(ClassSession).where(ClassSession.classroom_id == classroom.id).order_by(ClassSession.started_at.desc())
    sessions = db.scalars(query).all()
    return sessions

@router.get("/sessions/{session_id}", response_model=ClassSessionRead)
def get_session(session_id: int, db: DbSession, user: CurrentUser):
    session = find_session(session_id, db, user)
    return session