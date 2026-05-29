"""users テーブルの CRUD 操作"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Users
from .utils import err_handler


@err_handler
async def get_or_create_user(session: AsyncSession, username: str) -> Users:
    """指定した username のユーザーを取得し、存在しない場合は新規作成して返す。"""
    result = await session.execute(select(Users).where(Users.username == username))
    user: Users | None = result.scalar_one_or_none()
    if user is None:
        user = Users(username=username, created_at=date.today())
        session.add(user)
        await session.flush()
    return user


@err_handler
async def get_user_by_id(session: AsyncSession, user_id: int) -> Users | None:
    """指定した user_id のユーザーを取得する。存在しない場合は None を返す。"""
    result = await session.execute(select(Users).where(Users.id == user_id))
    return result.scalar_one_or_none()
