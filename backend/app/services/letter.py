"""
信件服务 — 创建信件、情感分析、亲密度计算、延迟回信
"""
import random
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.user import (
    Letter, User, Dialogue, FeaturedLetter, StrangerReply,
    INTIMACY_LEVELS,
)
from app.services.emotion import analyze_emotion, generate_reply, generate_mentor_message
from app.services.stranger import submit_stranger_letter
from app.services.dialogue import (
    generate_reply_received_notification,
    generate_intimacy_upgrade_message,
)
from app.config import settings


def calculate_reply_delay(emotion_score: float, intimacy_level: int) -> int:
    """
    根据情感分数和亲密度计算回信延迟时间（分钟）
    - 高情感分数 + 高亲密度 → 回信更快（更在乎你）
    - 低情感分数 + 低亲密度 → 回信更慢（没那么熟）
    - 加入随机性，让时间不固定
    """
    base_delay = {
        # (最小分数, 最大分数): (最小延迟, 最大延迟)
        (4, 5): (30, 60),
        (5, 6): (20, 45),
        (6, 7): (10, 30),
        (7, 8): (5, 15),
        (8, 9): (3, 10),
        (9, 10): (1, 5),
    }

    score = min(emotion_score, 10)
    for (lo, hi), (min_d, max_d) in base_delay.items():
        if lo <= score < hi:
            break
    else:
        min_d, max_d = 30, 60

    # 亲密度每升2级，延迟减少20%
    intimacy_discount = max(0.3, 1.0 - (intimacy_level - 1) * 0.1)
    min_d = int(min_d * intimacy_discount)
    max_d = int(max_d * intimacy_discount)

    # 开发模式：延迟大幅缩短（方便测试）
    if settings.ENV == "dev":
        min_d = max(1, min_d // 10)
        max_d = max(2, max_d // 10)

    return random.randint(min_d, max_d)


def calculate_intimacy_level(total_letters: int, total_score: float) -> int:
    """根据累计写信数和累计情感分数，计算当前亲密度等级"""
    new_level = 1
    for level, req in sorted(INTIMACY_LEVELS.items()):
        if total_letters >= req["min_letters"] and total_score >= req["min_score"]:
            new_level = level
    return new_level


async def create_letter(user_id: str, content: str, db: AsyncSession) -> dict:
    """
    创建信件完整流程：
    1. 创建信件记录
    2. 情感分析
    3. 计算亲密度变化
    4. 生成回信 + 延迟计算
    5. 精选信件判断
    6. 记录对话消息
    """
    # 获取当前用户
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return {"error": "用户不存在"}

    # 1. 创建信件记录
    letter = Letter(
        user_id=user_id,
        content=content,
        status="processing",
    )
    db.add(letter)
    await db.commit()
    await db.refresh(letter)

    # 2. 情感分析
    emotion_result = await analyze_emotion(content)
    emotion_score = emotion_result["score"]
    emotion_label = emotion_result["label"]

    letter.emotion_score = emotion_score
    letter.emotion_label = emotion_label

    # 3. 低分触发人生导师
    if emotion_score < settings.CONTENT_MODERATION_THRESHOLD:
        letter.status = "rejected"
        letter.mentor_triggered = True
        mentor_msg = await generate_mentor_message(content)
        letter.mentor_message = mentor_msg

        # 记录导师对话
        dialogue = Dialogue(
            user_id=user_id,
            dialogue_type="mentor",
            related_letter_id=letter.id,
            content=mentor_msg,
        )
        db.add(dialogue)
        await db.commit()
        await db.refresh(letter)

        return {
            "letter": letter,
            "action": "mentor",
            "mentor_message": mentor_msg,
        }

    # 4. 更新用户亲密度数据
    user.total_letters += 1
    user.total_emotion_score += emotion_score
    old_level = user.intimacy_level
    new_level = calculate_intimacy_level(user.total_letters, user.total_emotion_score)
    user.intimacy_level = new_level

    # 5. 生成 AI 回信
    reply = await generate_reply(content, emotion_score, emotion_label)
    letter.reply = reply

    # 6. 计算延迟回信
    delay_minutes = calculate_reply_delay(emotion_score, user.intimacy_level)
    letter.reply_delay_minutes = delay_minutes
    now = datetime.now(timezone.utc)
    letter.reply_ready_at = now + timedelta(minutes=delay_minutes)
    letter.status = "delivered"  # 信件已投递，等待回信
    letter.replied_at = None  # 还没真正回复
    letter.reply_sent = False

    # 7. 精选信件判断（情感分≥7的信件才有可能被精选）
    featured_result = None
    if emotion_score >= 7:
        featured_result = await submit_stranger_letter(
            user.nickname, content, emotion_label
        )
        if featured_result["is_selected"]:
            letter.is_featured = True
            letter.featured_title = featured_result["anonymous_title"]
            letter.featured_content = featured_result["anonymous_content"]
            # 创建精选信件记录
            featured = FeaturedLetter(
                original_letter_id=letter.id,
                title=featured_result["anonymous_title"],
                content=featured_result["anonymous_content"],
                emotion_label=emotion_label,
            )
            db.add(featured)

    # 8. 亲密度升级通知
    level_changed = False
    if new_level > old_level:
        level_changed = True
        level_info = INTIMACY_LEVELS[new_level]
        upgrade_msg = await generate_intimacy_upgrade_message(
            user.nickname, new_level, level_info["name"]
        )
        dialogue = Dialogue(
            user_id=user_id,
            dialogue_type="intimacy_up",
            content=upgrade_msg,
        )
        db.add(dialogue)

    # 9. 回信准备好的通知（延迟通知模拟——实际这里先创建，前端通过轮询获取）
    notify_msg = await generate_reply_received_notification(
        user.nickname, emotion_score
    )
    dialogue_notify = Dialogue(
        user_id=user_id,
        dialogue_type="reply_ready",
        related_letter_id=letter.id,
        content=notify_msg,
    )
    db.add(dialogue_notify)

    await db.commit()
    await db.refresh(letter)

    return {
        "letter": letter,
        "action": "reply",
        "emotion_score": emotion_score,
        "emotion_label": emotion_label,
        "delay_minutes": delay_minutes,
        "intimacy": {
            "old_level": old_level,
            "new_level": new_level,
            "level_name": INTIMACY_LEVELS[new_level]["name"],
            "level_changed": level_changed,
            "total_letters": user.total_letters,
        },
        "featured": featured_result,
    }


async def get_user_letters(
    user_id: str, db: AsyncSession, skip: int = 0, limit: int = 20
) -> list[Letter]:
    """获取用户的信件列表"""
    result = await db.execute(
        select(Letter)
        .where(Letter.user_id == user_id)
        .order_by(Letter.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


async def get_letter(
    letter_id: str, user_id: str, db: AsyncSession
) -> Letter | None:
    """获取单封信件详情"""
    result = await db.execute(
        select(Letter).where(Letter.id == letter_id, Letter.user_id == user_id)
    )
    return result.scalar_one_or_none()


async def check_and_deliver_replies(
    db: AsyncSession, user_id: str = None
) -> list[Letter]:
    """
    检查是否有延迟回信到期，标记为已发送
    前端定时轮询此接口
    """
    now = datetime.now(timezone.utc)
    query = select(Letter).where(
        Letter.status == "delivered",
        Letter.reply_ready_at <= now,
        Letter.reply_sent == False,
    )
    if user_id:
        query = query.where(Letter.user_id == user_id)

    result = await db.execute(query)
    letters = list(result.scalars().all())

    for letter in letters:
        letter.status = "replied"
        letter.replied_at = now
        letter.reply_sent = True

    if letters:
        await db.commit()

    return letters
