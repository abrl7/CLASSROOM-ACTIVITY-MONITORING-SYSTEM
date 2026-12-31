from pydantic import BaseModel, Field


class EnrollmentCreate(BaseModel):
    student_id: int
    roll_number: str = Field(min_length=1, max_length=20)


class EnrolledStudentRead(BaseModel):
    student_id: int
    name: str
    roll_number: str