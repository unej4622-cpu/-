"""
数据模型 — 用户、信件、对话消息、精选信件
"""
import uuid
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, Float, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


# ==================== 亲密度等级定义 ====================
# 每个等级的名称、解锁条件和描述
INTIMACY_LEVELS = {
    1: {"name": "初识",    "min_letters": 0,   "min_score": 0,   "desc": "我们刚认识"},
    2: {"name": "点头之交", "min_letters": 2,   "min_score": 0,   "desc": "见过几次面了"},
    3: {"name": "笔友",    "min_letters": 5,   "min_score": 30,  "desc": "开始互相写信了"},
    4: {"name": "朋友",    "min_letters": 10,  "min_score": 60,  "desc": "可以聊聊心事了"},
    5: {"name": "好友",    "min_letters": 18,  "min_score": 100, "desc": "有些话只对你说"},
    6: {"name": "知己",    "min_letters": 28,  "min_score": 150, "desc": "懂你的喜怒哀乐"},
    7: {"name": "灵魂伴侣", "min_letters": 40,  "min_score": 210, "desc": "无言也默契"},
    8: {"name": "引路人",  "min_letters": 55,  "min_score": 280, "desc": "互相照亮前路"},
    9: {"name": "守护者",  "min_letters": 75,  "min_score": 370, "desc": "风雨同行"},
    10: {"name": "命运之交", "min_letters": 100, "min_score": 500, "desc": "一生的朋友"},
}


class User(Base):
    """用户模型"""
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    phone: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    nickname: Mapped[str] = mapped_column(String(50), default="未命名")
    avatar_url: Mapped[str] = mapped_column(String(500), default="")
    password_hash: Mapped[str] = mapped_column(String(200))

    # 亲密度系统
    intimacy_level: Mapped[int] = mapped_column(Integer, default=1)
    total_letters: Mapped[int] = mapped_column(Integer, default=0)       # 累计写信数
    total_emotion_score: Mapped[float] = mapped_column(Float, default=0)  # 累计情感分数

    # 随机问候追踪（避免每天重复问候）
    last_greeting_date: Mapped[str] = mapped_column(String(10), default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    letters: Mapped[list["Letter"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    dialogues: Mapped[list["Dialogue"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Letter(Base):
    """信件模型"""
    __tablename__ = "letters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(Text)

    # 情感分析结果
    emotion_score: Mapped[float] = mapped_column(Float, nullable=True)
    emotion_label: Mapped[str] = mapped_column(String(50), default="")

    # AI 回信
    reply: Mapped[str] = mapped_column(Text, default="")
    reply_sent: Mapped[bool] = mapped_column(Boolean, default=False)

    # 延迟回信机制
    status: Mapped[str] = mapped_column(String(20), default="pending")
    # pending → processing → replied / rejected
    # 新增：pending → delivered → replied（等待投递中 → 已投递 → 已回复）
    reply_delay_minutes: Mapped[int] = mapped_column(Integer, default=0)  # 延迟分钟数
    reply_ready_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)  # 回信可发送的时间
    replied_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    # 人生导师
    mentor_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    mentor_message: Mapped[str] = mapped_column(Text, default="")

    # 陌生人精选（匿名版）
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    featured_title: Mapped[str] = mapped_column(String(100), default="")
    featured_content: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="letters")


class Dialogue(Base):
    """
    对话消息模型 — AI 主动发起的对话/问候
    替代推送通知，以对话形式呈现
    """
    __tablename__ = "dialogues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"))

    # 对话类型
    dialogue_type: Mapped[str] = mapped_column(String(30), default="greeting")
    # greeting     — 每日问候
    # reply_ready  — 回信准备好了，提醒用户
    # intimacy_up  — 亲密度升级通知
    # mentor       — 人生导师介入

    # 关联的信件（可选）
    related_letter_id: Mapped[str] = mapped_column(String(36), nullable=True)

    # 消息内容
    content: Mapped[str] = mapped_column(Text)

    # 用户是否已读
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="dialogues")


class FeaturedLetter(Base):
    """
    精选信件模型 — 陌生人可见的匿名信件
    """
    __tablename__ = "featured_letters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # 原始信件（不直接暴露）
    original_letter_id: Mapped[str] = mapped_column(String(36), ForeignKey("letters.id"))

    # 匿名展示内容
    title: Mapped[str] = mapped_column(String(100), default="")
    content: Mapped[str] = mapped_column(Text)
    emotion_label: Mapped[str] = mapped_column(String(50), default="")

    # 陌生人的回信数量
    reply_count: Mapped[int] = mapped_column(Integer, default=0)

    # 是否精选（后台管理）
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    stranger_replies: Mapped[list["StrangerReply"]] = relationship(back_populates="featured_letter", cascade="all, delete-orphan")


class StrangerReply(Base):
    """
    陌生人对精选信件的回信
    """
    __tablename__ = "stranger_replies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    featured_letter_id: Mapped[str] = mapped_column(String(36), ForeignKey("featured_letters.id"))

    # 回信人（可以匿名或显示昵称）
    replier_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    replier_nickname: Mapped[str] = mapped_column(String(50), default="匿名")
    is_anonymous: Mapped[bool] = mapped_column(Boolean, default=True)

    content: Mapped[str] = mapped_column(Text)

    # AI 对回信人的温暖回应
    ai_response: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    featured_letter: Mapped["FeaturedLetter"] = relationship(back_populates="stranger_replies")
