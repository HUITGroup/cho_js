"""hashtags テーブルの CRUD 操作"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Hashtags
from .utils import err_handler


@err_handler
async def get_all_hashtags(session: AsyncSession) -> list[str]:
    """存在するすべてのハッシュタグ名のリストを返す。"""
    result = await session.execute(select(Hashtags.name))
    return [row.name for row in result.all()]
