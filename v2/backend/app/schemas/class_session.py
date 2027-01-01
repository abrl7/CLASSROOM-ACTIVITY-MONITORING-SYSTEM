from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

class ClassSessionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    

class ClassSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int = Field(..., description="ID of the class session")
    classroom_id: int = Field(..., description="ID of the classroom")
    title: str = Field(..., description="Title of the class session")
    started_at: datetime = Field(..., description="Timestamp when the class session started")
    ended_at: datetime | None = Field(..., description="Timestamp when the class session ended, if applicable")