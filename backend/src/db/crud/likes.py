"""likes テーブルの CRUD 操作"""

from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Likes
from .utils import err_handler


@err_handler
async def add_like(session: AsyncSession, user_id: int, post_id: int) -> int | None:
    """いいねを追加し新しい like_count を返す。既にいいね済みの場合は None を返す。"""
    existing = await session.execute(
        select(Likes).where(Likes.user_id == user_id, Likes.post_id == post_id)
    )
    if existing.scalar_one_or_none() is not None:
        return None

    session.add(Likes(user_id=user_id, post_id=post_id, created_at=date.today()))
    await session.flush()

    count_result = await session.execute(
        select(func.count()).select_from(Likes).where(Likes.post_id == post_id)
    )
    return count_result.scalar_one()


@err_handler
async def remove_like(session: AsyncSession, user_id: int, post_id: int) -> int:
    """いいねを削除し新しい like_count を返す。"""
    await session.execute(
        delete(Likes).where(Likes.user_id == user_id, Likes.post_id == post_id)
    )

    count_result = await session.execute(
        select(func.count()).select_from(Likes).where(Likes.post_id == post_id)
    )
    return count_result.scalar_one()
