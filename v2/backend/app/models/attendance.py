from app.database import Base
from sqlalchemy import ForeignKey,UniqueConstraint, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
    UniqueConstraint("session_id", "student_id", name="uq_attendance_session_student"),
)
    
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", name="fk_attendance_session_id", ondelete="CASCADE")
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", name="fk_attendance_student_id", ondelete="CASCADE")
    )
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    