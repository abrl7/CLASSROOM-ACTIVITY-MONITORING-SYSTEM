from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("classroom_id", "student_id", name="uq_enrollments_classroom_student"),
        UniqueConstraint("classroom_id", "roll_number", name="uq_enrollments_classroom_roll"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    classroom_id: Mapped[int] = mapped_column(
        ForeignKey("classrooms.id", name="fk_enrollments_classroom_id", ondelete="CASCADE")
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", name="fk_enrollments_student_id", ondelete="CASCADE")
    )
    roll_number: Mapped[str] = mapped_column(String(20))