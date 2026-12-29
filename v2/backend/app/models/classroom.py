from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, func,ForeignKey,UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_classrooms_capacity_positive"),
        UniqueConstraint("owner_id", "name", name="uq_classrooms_owner_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    capacity: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_classrooms_owner_id", ondelete="RESTRICT")
    )