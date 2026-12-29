from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field,field_validator


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    
    @field_validator("email")
    @classmethod
    def lowercase_email(cls, email: EmailStr) -> EmailStr:
        return email.lower()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    created_at: datetime
    
    
class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    
    @field_validator("email")
    @classmethod
    def lowercase_email(cls, email: EmailStr) -> EmailStr:
        return email.lower()