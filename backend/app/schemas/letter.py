from pydantic import BaseModel
from datetime import datetime


class LetterCreate(BaseModel):
    content: str


class LetterResponse(BaseModel):
    id: str
    content: str
    emotion_score: float | None
    emotion_label: str
    status: str
    reply: str
    reply_sent: bool
    reply_delay_minutes: int
    mentor_triggered: bool
    is_featured: bool
    created_at: datetime
    replied_at: datetime | None

    class Config:
        from_attributes = True


class LetterWriteResponse(BaseModel):
    """写信接口的完整响应"""
    status: str
    letter_id: str
    emotion_score: float | None = None
    emotion_label: str = ""
    reply: str = ""
    mentor_message: str = ""
    delay_minutes: int = 0
    intimacy: dict | None = None


class MentorMessage(BaseModel):
    letter_id: str
    message: str
