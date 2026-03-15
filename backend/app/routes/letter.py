from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.user import User, Letter, INTIMACY_LEVELS
from app.schemas.user import UserResponse
from app.services.auth import get_current_user
from app.services.letter import (
    create_letter,
    get_user_letters,
    get_letter,
    check_and_deliver_replies,
    calculate_intimacy_level,
)
from app.schemas.letter import LetterCreate, LetterResponse, LetterWriteResponse
from typing import Optional

router = APIRouter(prefix="/api/letters", tags=["信件"])


@router.post("/write")
async def write_letter(
    data: LetterCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交信件，触发情感分析和回信"""
    if not data.content or len(data.content.strip()) < 5:
        raise HTTPException(status_code=400, detail="信件内容太短，请至少写5个字")

    result = await create_letter(current_user.id, data.content.strip(), db)

    if result["action"] == "mentor":
        return LetterWriteResponse(
            status="mentor",
            letter_id=result["letter"].id,
            mentor_message=result["mentor_message"],
            delay_minutes=0,
        )

    return LetterWriteResponse(
        status="replied",
        letter_id=result["letter"].id,
        emotion_score=result["emotion_score"],
        emotion_label=result["emotion_label"],
        reply=result["letter"].reply,
        delay_minutes=result["delay_minutes"],
        intimacy=result["intimacy"],
    )


@router.get("", response_model=list[LetterResponse])
async def list_letters(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取信件列表"""
    letters = await get_user_letters(current_user.id, db, skip, limit)
    return letters


@router.get("/check-replies", response_model=dict)
async def check_replies(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    检查是否有延迟回信已到时间
    前端每隔30秒轮询此接口
    返回新送达的回信列表
    """
    delivered = await check_and_deliver_replies(db, current_user.id)
    return {
        "has_new": len(delivered) > 0,
        "new_replies": [
            {
                "letter_id": l.id,
                "reply": l.reply,
                "emotion_score": l.emotion_score,
                "emotion_label": l.emotion_label,
            }
            for l in delivered
        ],
    }


@router.get("/{letter_id}", response_model=LetterResponse)
async def get_letter_detail(
    letter_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取信件详情（含回信）"""
    letter = await get_letter(letter_id, current_user.id, db)
    if not letter:
        raise HTTPException(status_code=404, detail="信件不存在")
    return letter
