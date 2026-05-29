"""posts テーブルの CRUD 操作"""

from datetime import date
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Hashtags, Likes, PostHashtags, Posts, Users
from .utils import err_handler


def _fmt_date(d: date) -> str:
    return f"{d.isoformat()}T00:00:00Z"


async def _build_posts_list(
    session: AsyncSession,
    posts: list[Posts],
    current_user_id: int | None,
) -> list[dict[str, Any]]:
    """投稿リストにユーザー名・ハッシュタグ・いいね情報を付加して返す。"""
    if not posts:
        return []

    post_ids: list[int] = [p.id for p in posts]
    user_ids: list[int] = list({p.user_id for p in posts})

    users_result = await session.execute(
        select(Users.id, Users.username).where(Users.id.in_(user_ids))
    )
    user_map: dict[int, str] = {row.id: row.username for row in users_result.all()}

    tags_result = await session.execute(
        select(PostHashtags.post_id, Hashtags.name)
        .join(Hashtags, PostHashtags.hashtag_id == Hashtags.id)
        .where(PostHashtags.post_id.in_(post_ids))
    )
    post_tags_map: dict[int, list[str]] = {}
    for row in tags_result.all():
        post_tags_map.setdefault(row.post_id, []).append(row.name)

    counts_result = await session.execute(
        select(Likes.post_id, func.count().label("cnt"))
        .where(Likes.post_id.in_(post_ids))
        .group_by(Likes.post_id)
    )
    like_count_map: dict[int, int] = {row.post_id: row.cnt for row in counts_result.all()}

    liked_set: set[int] = set()
    if current_user_id is not None:
        liked_result = await session.execute(
            select(Likes.post_id).where(
                Likes.post_id.in_(post_ids),
                Likes.user_id == current_user_id,
            )
        )
        liked_set = {row.post_id for row in liked_result.all()}

    repost_source_ids: list[int] = [
        p.repost_of for p in posts if p.repost_of is not None
    ]
    repost_origin_map: dict[int, dict[str, Any]] = {}
    if repost_source_ids:
        orig_result = await session.execute(
            select(Posts, Users.username)
            .join(Users, Posts.user_id == Users.id)
            .where(Posts.id.in_(repost_source_ids))
        )
        for orig_post, orig_username in orig_result.all():
            repost_origin_map[orig_post.id] = {
                "id": orig_post.id,
                "username": orig_username,
                "body": orig_post.body,
                "image_base64": orig_post.image_base64,
                "created_at": _fmt_date(orig_post.created_at),
            }

    return [
        {
            "id": p.id,
            "user_id": p.user_id,
            "username": user_map.get(p.user_id, ""),
            "body": p.body,
            "image_base64": p.image_base64,
            "hashtags": post_tags_map.get(p.id, []),
            "like_count": like_count_map.get(p.id, 0),
            "liked_by_me": p.id in liked_set,
            "repost_of": repost_origin_map.get(p.repost_of) if p.repost_of is not None else None,
            "created_at": _fmt_date(p.created_at),
        }
        for p in posts
    ]


@err_handler
async def get_posts(
    session: AsyncSession,
    hashtag: str | None,
    current_user_id: int | None,
) -> list[dict[str, Any]]:
    """全投稿を新着順で返す。hashtag 指定時はそのタグの投稿のみ絞り込む。"""
    if hashtag is not None:
        stmt = (
            select(Posts)
            .join(PostHashtags, Posts.id == PostHashtags.post_id)
            .join(Hashtags, PostHashtags.hashtag_id == Hashtags.id)
            .where(Hashtags.name == hashtag)
            .order_by(Posts.created_at.desc(), Posts.id.desc())
        )
    else:
        stmt = select(Posts).order_by(Posts.created_at.desc(), Posts.id.desc())

    result = await session.execute(stmt)
    posts = list(result.scalars().all())
    return await _build_posts_list(session, posts, current_user_id)


@err_handler
async def get_post_by_id(session: AsyncSession, post_id: int) -> Posts | None:
    """指定した post_id の投稿を返す。存在しない場合は None。"""
    result = await session.execute(select(Posts).where(Posts.id == post_id))
    return result.scalar_one_or_none()


@err_handler
async def create_post_with_hashtags(
    session: AsyncSession,
    user_id: int,
    body: str | None,
    image_base64: str | None,
    hashtag_names: list[str],
) -> dict[str, Any]:
    """投稿を作成してハッシュタグを upsert・紐付けし、レスポンス用 dict を返す。"""
    post = Posts(
        user_id=user_id,
        body=body,
        image_base64=image_base64,
        created_at=date.today(),
    )
    session.add(post)
    await session.flush()

    for name in hashtag_names:
        tag_result = await session.execute(
            select(Hashtags).where(Hashtags.name == name)
        )
        tag: Hashtags | None = tag_result.scalar_one_or_none()
        if tag is None:
            tag = Hashtags(name=name)
            session.add(tag)
            await session.flush()
        session.add(PostHashtags(post_id=post.id, hashtag_id=tag.id))

    if hashtag_names:
        await session.flush()

    user_result = await session.execute(
        select(Users.username).where(Users.id == user_id)
    )
    username: str = user_result.scalar_one()

    return {
        "id": post.id,
        "user_id": post.user_id,
        "username": username,
        "body": post.body,
        "image_base64": post.image_base64,
        "hashtags": hashtag_names,
        "like_count": 0,
        "liked_by_me": False,
        "repost_of": None,
        "created_at": _fmt_date(post.created_at),
    }


@err_handler
async def create_repost(
    session: AsyncSession,
    user_id: int,
    original_post_id: int,
) -> dict[str, Any] | None:
    """指定投稿のリポストを作成する。元投稿が存在しない場合は None を返す。"""
    orig_result = await session.execute(
        select(Posts, Users.username)
        .join(Users, Posts.user_id == Users.id)
        .where(Posts.id == original_post_id)
    )
    orig_row = orig_result.first()
    if orig_row is None:
        return None

    orig_post: Posts
    orig_username: str
    orig_post, orig_username = orig_row

    user_result = await session.execute(
        select(Users.username).where(Users.id == user_id)
    )
    username: str = user_result.scalar_one()

    repost = Posts(
        user_id=user_id,
        body=None,
        image_base64=None,
        repost_of=original_post_id,
        created_at=date.today(),
    )
    session.add(repost)
    await session.flush()

    return {
        "id": repost.id,
        "user_id": repost.user_id,
        "username": username,
        "body": None,
        "image_base64": None,
        "hashtags": [],
        "like_count": 0,
        "liked_by_me": False,
        "repost_of": {
            "id": orig_post.id,
            "username": orig_username,
            "body": orig_post.body,
            "image_base64": orig_post.image_base64,
            "created_at": _fmt_date(orig_post.created_at),
        },
        "created_at": _fmt_date(repost.created_at),
    }


@err_handler
async def delete_post(session: AsyncSession, post_id: int) -> None:
    """投稿とそれを参照するリポストを、関連するいいね・タグリンクごと削除する。"""
    reposts_result = await session.execute(
        select(Posts.id).where(Posts.repost_of == post_id)
    )
    repost_ids: list[int] = [row[0] for row in reposts_result.all()]

    all_ids: list[int] = [post_id, *repost_ids]

    await session.execute(delete(Likes).where(Likes.post_id.in_(all_ids)))
    await session.execute(delete(PostHashtags).where(PostHashtags.post_id.in_(all_ids)))
    if repost_ids:
        await session.execute(delete(Posts).where(Posts.id.in_(repost_ids)))
    await session.execute(delete(Posts).where(Posts.id == post_id))
