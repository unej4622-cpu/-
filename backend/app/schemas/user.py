from pydantic import BaseModel, EmailStr
from datetime import datetime


class UserCreate(BaseModel):
    phone: str
    password: str
    nickname: str = "未命名"


class UserLogin(BaseModel):
    phone: str
    password: str


class UserResponse(BaseModel):
    id: str
    phone: str
    nickname: str
    avatar_url: str
    intimacy_level: int
    created_at: datetime

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    nickname: str | None = None
    avatar_url: str | None = None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: str | None = None
