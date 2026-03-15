from pydantic import BaseModel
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
    total_letters: int
    total_emotion_score: float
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


# ==================== 亲密度 ====================

class IntimacyInfo(BaseModel):
    """亲密度信息"""
    level: int
    name: str
    desc: str
    total_letters: int
    total_score: float
    next_level: int | None = None
    next_level_letters: int | None = None
    next_level_score: float | None = None
    progress_letters: float = 0.0  # 到下一级的进度百分比（写信数）
    progress_score: float = 0.0     # 到下一级的进度百分比（情感分）


# ==================== 对话 ====================

class DialogueResponse(BaseModel):
    """AI 对话消息"""
    id: str
    dialogue_type: str
    content: str
    related_letter_id: str | None = None
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ==================== 精选信件 ====================

class FeaturedLetterResponse(BaseModel):
    """精选信件（匿名）"""
    id: str
    title: str
    content: str
    emotion_label: str
    reply_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class StrangerReplyCreate(BaseModel):
    """给陌生人信件写回信"""
    content: str
    is_anonymous: bool = True


class StrangerReplyResponse(BaseModel):
    """陌生人回信"""
    id: str
    featured_letter_id: str
    replier_nickname: str
    is_anonymous: bool
    content: str
    ai_response: str
    created_at: datetime

    class Config:
        from_attributes = True


class FeaturedLetterDetailResponse(FeaturedLetterResponse):
    """精选信件详情（含回信列表）"""
    replies: list[StrangerReplyResponse] = []
