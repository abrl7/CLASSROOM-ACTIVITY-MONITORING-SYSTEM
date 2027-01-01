from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

class AttendanceCreate(BaseModel):
    student_id: int = Field(..., description="ID of the student")
    
class AttendanceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    student_id: int= Field(..., description="ID of the student")
    name: str = Field(..., description="Name of the student")
    roll_number: str = Field(..., description="Roll number of the student")
    first_seen_at: datetime | None = Field(..., description="Timestamp when the student was first seen in the session")