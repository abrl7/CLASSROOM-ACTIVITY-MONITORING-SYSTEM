from sqlalchemy import DateTime, String, func,ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

from app.database import Base

class Student(Base):
    __tablename__="students"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", name="fk_students_owner_id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str]= mapped_column(String(100),nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
