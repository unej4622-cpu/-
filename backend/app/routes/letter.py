from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.user import User, Letter
from app.schemas.letter import LetterCreate, LetterResponse, MentorMessage
from app.services.auth import get_current_user
from app.services.letter import create_letter, get_user_letters, get_letter
from typing import Optional

router = APIRouter(prefix="/api/letters", tags=["信件"])


@router.post("/write", response_model=dict)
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
        return {
            "status": "mentor",
            "letter_id": result["letter"].id,
            "mentor_message": result["mentor_message"],
        }

    return {
        "status": "replied",
        "letter_id": result["letter"].id,
        "emotion_score": result["letter"].emotion_score,
        "emotion_label": result["letter"].emotion_label,
        "reply": result["letter"].reply,
    }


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
