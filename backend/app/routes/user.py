from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.user import User
from app.services.auth import get_current_user

router = APIRouter(prefix="/api/user", tags=["用户"])


@router.get("/intimacy")
async def get_intimacy(current_user: User = Depends(get_current_user)):
    """获取亲密度信息"""
    return {
        "level": current_user.intimacy_level,
        "nickname": current_user.nickname,
    }


@router.get("/stats")
async def get_user_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取用户统计"""
    from sqlalchemy import func, select
    from app.models.user import Letter

    total_letters = (await db.execute(
        select(func.count(Letter.id)).where(Letter.user_id == current_user.id)
    )).scalar() or 0

    total_replies = (await db.execute(
        select(func.count(Letter.id)).where(
            Letter.user_id == current_user.id,
            Letter.reply_sent == True,
        )
    )).scalar() or 0

    return {
        "total_letters": total_letters,
        "total_replies": total_replies,
        "intimacy_level": current_user.intimacy_level,
        "member_days": 1,  # TODO: 计算注册天数
    }
