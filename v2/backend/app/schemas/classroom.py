from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

class ClassroomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    capacity: int = Field(gt=0)
    
    
class ClassroomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity: int
    created_at: datetime
    
class ClassroomUpdate(BaseModel):
    name: str = Field(default=None, min_length=1, max_length=100)
    capacity: int = Field(default=None, gt=0)

    