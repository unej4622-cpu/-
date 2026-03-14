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
    mentor_triggered: bool
    created_at: datetime
    replied_at: datetime | None

    class Config:
        from_attributes = True


class LetterWithReply(LetterResponse):
    pass


class MentorMessage(BaseModel):
    letter_id: str
    message: str
