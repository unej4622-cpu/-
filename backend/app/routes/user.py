from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.models.user import (
    User, Letter, Dialogue, FeaturedLetter, StrangerReply,
    INTIMACY_LEVELS,
)
from app.schemas.user import (
    DialogueResponse,
    FeaturedLetterResponse,
    FeaturedLetterDetailResponse,
    StrangerReplyCreate,
    StrangerReplyResponse,
    IntimacyInfo,
)
from app.services.auth import get_current_user
from app.services.dialogue import generate_daily_greeting
from app.services.stranger import generate_stranger_reply
from datetime import datetime, date

router_user = APIRouter(prefix="/api/user", tags=["用户"])
router_dialogue = APIRouter(prefix="/api/dialogues", tags=["对话"])
router_featured = APIRouter(prefix="/api/featured", tags=["精选信件"])


# ==================== 用户相关 ====================

@router_user.get("/intimacy", response_model=IntimacyInfo)
async def get_intimacy(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前亲密度信息"""
    # 重新获取最新的用户数据
    result = await db.execute(select(User).where(User.id == current_user.id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    current_level = calculate_intimacy_level_for_user(user)
    level_info = INTIMACY_LEVELS[current_level]

    # 计算下一级的信息
    next_level = None
    next_level_letters = None
    next_level_score = None
    progress_letters = 100.0
    progress_score = 100.0

    if current_level < 10:
        next_level = current_level + 1
        next_info = INTIMACY_LEVELS[next_level]
        next_level_letters = next_info["min_letters"]
        next_level_score = next_info["min_score"]

        current_req = INTIMACY_LEVELS[current_level]
        # 写信数进度
        if next_level_letters > current_req["min_letters"]:
            progress_letters = min(100.0,
                (user.total_letters - current_req["min_letters"]) /
                (next_level_letters - current_req["min_letters"]) * 100
            )
        # 情感分进度
        if next_level_score > current_req["min_score"]:
            progress_score = min(100.0,
                (user.total_emotion_score - current_req["min_score"]) /
                (next_level_score - current_req["min_score"]) * 100
            )

    return IntimacyInfo(
        level=current_level,
        name=level_info["name"],
        desc=level_info["desc"],
        total_letters=user.total_letters,
        total_score=user.total_emotion_score,
        next_level=next_level,
        next_level_letters=next_level_letters,
        next_level_score=next_level_score,
        progress_letters=max(0, progress_letters),
        progress_score=max(0, progress_score),
    )


@router_user.get("/stats")
async def get_user_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取用户统计信息"""
    result = await db.execute(select(User).where(User.id == current_user.id))
    user = result.scalar_one_or_none()

    # 信件总数
    letter_count_result = await db.execute(
        select(func.count()).where(Letter.user_id == current_user.id)
    )
    letter_count = letter_count_result.scalar() or 0

    # 精选信件数
    featured_count_result = await db.execute(
        select(func.count()).where(
            Letter.user_id == current_user.id,
            Letter.is_featured == True,
        )
    )
    featured_count = featured_count_result.scalar() or 0

    current_level = calculate_intimacy_level_for_user(user)

    return {
        "total_letters": letter_count,
        "featured_count": featured_count,
        "intimacy_level": current_level,
        "intimacy_name": INTIMACY_LEVELS[current_level]["name"],
        "total_emotion_score": round(user.total_emotion_score, 1),
        "unread_dialogues": user.total_emotion_score,  # 会被下面替换
    }


def calculate_intimacy_level_for_user(user: User) -> int:
    """根据用户的累计数据计算亲密度等级"""
    new_level = 1
    for level, req in sorted(INTIMACY_LEVELS.items()):
        if user.total_letters >= req["min_letters"] and user.total_emotion_score >= req["min_score"]:
            new_level = level
    return new_level


# ==================== AI 对话 ====================

@router_dialogue.get("", response_model=list[DialogueResponse])
async def list_dialogues(
    unread_only: bool = False,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取 AI 对话列表（最新在前）"""
    query = (
        select(Dialogue)
        .where(Dialogue.user_id == current_user.id)
        .order_by(Dialogue.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        query = query.where(Dialogue.is_read == False)

    result = await db.execute(query)
    dialogues = list(result.scalars().all())

    # 标记为已读
    for d in dialogues:
        if not d.is_read:
            d.is_read = True
    if dialogues:
        await db.commit()

    return dialogues


@router_dialogue.get("/greeting")
async def get_daily_greeting(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    获取每日 AI 问候
    如果今天已经生成过，返回已有的
    如果没有，生成一条新的
    """
    result = await db.execute(select(User).where(User.id == current_user.id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    today = date.today().isoformat()

    # 今天已经问候过了
    if user.last_greeting_date == today:
        result = await db.execute(
            select(Dialogue)
            .where(
                Dialogue.user_id == current_user.id,
                Dialogue.dialogue_type == "greeting",
            )
            .order_by(Dialogue.created_at.desc())
            .limit(1)
        )
        greeting = result.scalar_one_or_none()
        if greeting:
            return {"greeting": greeting.content, "is_new": False}

    # 获取最近的情感类型
    emotions_result = await db.execute(
        select(Letter.emotion_label)
        .where(Letter.user_id == current_user.id)
        .order_by(Letter.created_at.desc())
        .limit(5)
    )
    recent_emotions = [r[0] for r in emotions_result.all() if r[0]]

    # 生成新问候
    greeting_text = await generate_daily_greeting(
        user.nickname, user.intimacy_level, recent_emotions
    )

    # 保存
    user.last_greeting_date = today
    dialogue = Dialogue(
        user_id=current_user.id,
        dialogue_type="greeting",
        content=greeting_text,
    )
    db.add(dialogue)
    await db.commit()

    return {"greeting": greeting_text, "is_new": True}


@router_dialogue.get("/unread-count")
async def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取未读对话数量"""
    result = await db.execute(
        select(func.count())
        .where(
            Dialogue.user_id == current_user.id,
            Dialogue.is_read == False,
        )
    )
    count = result.scalar() or 0
    return {"unread_count": count}


# ==================== 精选信件（陌生人） ====================

@router_featured.get("", response_model=list[FeaturedLetterResponse])
async def list_featured_letters(
    skip: int = 0,
    limit: int = 10,
    emotion: str = None,
    db: AsyncSession = Depends(get_db),
):
    """
    获取精选信件列表（匿名）
    不需要登录即可查看
    """
    query = (
        select(FeaturedLetter)
        .where(FeaturedLetter.is_active == True)
        .order_by(FeaturedLetter.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    if emotion:
        query = query.where(FeaturedLetter.emotion_label == emotion)

    result = await db.execute(query)
    return list(result.scalars().all())


@router_featured.get("/random", response_model=FeaturedLetterResponse)
async def get_random_featured_letter(
    db: AsyncSession = Depends(get_db),
):
    """随机获取一封精选信件（类似"信箱"体验）"""
    import random as rnd
    result = await db.execute(
        select(FeaturedLetter)
        .where(FeaturedLetter.is_active == True)
        .order_by(FeaturedLetter.created_at.desc())
    )
    letters = list(result.scalars().all())
    if not letters:
        raise HTTPException(status_code=404, detail="暂无精选信件")
    letter = rnd.choice(letters)
    return letter


@router_featured.get("/{letter_id}", response_model=FeaturedLetterDetailResponse)
async def get_featured_letter_detail(
    letter_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取精选信件详情（含陌生人回信列表）"""
    result = await db.execute(
        select(FeaturedLetter).where(FeaturedLetter.id == letter_id)
    )
    letter = result.scalar_one_or_none()
    if not letter:
        raise HTTPException(status_code=404, detail="信件不存在")

    replies_result = await db.execute(
        select(StrangerReply)
        .where(StrangerReply.featured_letter_id == letter_id)
        .order_by(StrangerReply.created_at.desc())
    )
    replies = list(replies_result.scalars().all())

    return FeaturedLetterDetailResponse(
        id=letter.id,
        title=letter.title,
        content=letter.content,
        emotion_label=letter.emotion_label,
        reply_count=letter.reply_count,
        created_at=letter.created_at,
        replies=replies,
    )


@router_featured.post("/{letter_id}/reply", response_model=StrangerReplyResponse)
async def reply_to_featured_letter(
    letter_id: str,
    data: StrangerReplyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """给精选信件写回信（陌生人之间的温暖传递）"""
    if not data.content or len(data.content.strip()) < 5:
        raise HTTPException(status_code=400, detail="回信内容太短，请至少写5个字")

    # 获取精选信件
    result = await db.execute(
        select(FeaturedLetter).where(FeaturedLetter.id == letter_id)
    )
    featured = result.scalar_one_or_none()
    if not featured:
        raise HTTPException(status_code=404, detail="信件不存在")

    # 创建回信
    nickname = "匿名" if data.is_anonymous else current_user.nickname
    reply = StrangerReply(
        featured_letter_id=letter_id,
        replier_id=current_user.id if not data.is_anonymous else None,
        replier_nickname=nickname,
        is_anonymous=data.is_anonymous,
        content=data.content.strip(),
    )
    db.add(reply)

    # 更新回信数
    featured.reply_count += 1

    # AI 对回信人的温暖回应
    ai_resp = await generate_stranger_reply(
        featured.content, featured.title, data.content
    )
    reply.ai_response = ai_resp

    await db.commit()
    await db.refresh(reply)

    return reply
