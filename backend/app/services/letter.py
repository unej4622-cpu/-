from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.models.user import Letter
from app.services.emotion import analyze_emotion, generate_reply, generate_mentor_message
from app.config import settings


async def create_letter(user_id: str, content: str, db: AsyncSession) -> dict:
    """创建信件并进行情感分析"""
    # 创建信件记录
    letter = Letter(
        user_id=user_id,
        content=content,
        status="processing",
    )
    db.add(letter)
    await db.commit()
    await db.refresh(letter)

    # 情感分析
    emotion_result = await analyze_emotion(content)
    emotion_score = emotion_result["score"]
    emotion_label = emotion_result["label"]

    # 更新情感分析结果
    letter.emotion_score = emotion_score
    letter.emotion_label = emotion_label

    if emotion_score < settings.CONTENT_MODERATION_THRESHOLD:
        # 低分：触发人生导师
        letter.status = "rejected"
        letter.mentor_triggered = True
        mentor_msg = await generate_mentor_message(content)
        await db.commit()
        return {
            "letter": letter,
            "action": "mentor",
            "mentor_message": mentor_msg,
        }

    # 生成回信
    reply = await generate_reply(content, emotion_score, emotion_label)
    letter.reply = reply
    letter.status = "replied"
    
    # 根据情感分数决定模拟等待时间（实际场景中应该是异步延迟发送）
    if emotion_score >= 7:
        letter.replied_at = datetime.utcnow()  # 真实场景延迟5-15分钟
    else:
        letter.replied_at = datetime.utcnow()  # 真实场景延迟30-60分钟
    
    letter.reply_sent = True
    await db.commit()
    await db.refresh(letter)

    return {
        "letter": letter,
        "action": "reply",
    }


async def get_user_letters(user_id: str, db: AsyncSession, skip: int = 0, limit: int = 20) -> list[Letter]:
    """获取用户的信件列表"""
    result = await db.execute(
        select(Letter)
        .where(Letter.user_id == user_id)
        .order_by(Letter.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_letter(letter_id: str, user_id: str, db: AsyncSession) -> Letter | None:
    """获取单封信件详情"""
    result = await db.execute(
        select(Letter).where(Letter.id == letter_id, Letter.user_id == user_id)
    )
    return result.scalar_one_or_none()
