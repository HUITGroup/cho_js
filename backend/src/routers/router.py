"""API エンドポイント定義"""

import secrets
from typing import Final

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from ..db import crud
from ..schemas import (
    CreatePostRequest,
    LikeCountResponse,
    LoginRequest,
    MessageResponse,
    PostResponse,
    RepostOfResponse,
    UserResponse,
)

router = APIRouter(prefix="/api")

SESSION_COOKIE_NAME: Final[str] = "session_id"
_sessions: dict[str, int] = {}  # session_id -> user_id


# ---------------------------------------------------------------------------
# セッションヘルパー
# ---------------------------------------------------------------------------

def _create_session(user_id: int) -> str:
    """セッション ID を生成して in-memory ストアに保存し、セッション ID を返す。"""
    session_id = secrets.token_hex(32)
    _sessions[session_id] = user_id
    return session_id


def _resolve_user_id(request: Request) -> int | None:
    """Cookie からセッション ID を取り出してユーザー ID を返す。未ログインは None。"""
    session_id: str | None = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id is None:
        return None
    return _sessions.get(session_id)


async def get_optional_user_id(request: Request) -> int | None:
    """ログイン中のユーザー ID を返す依存関数。未ログインは None。"""
    return _resolve_user_id(request)


async def require_login(request: Request) -> int:
    """ログイン必須の依存関数。未ログイン時は 401 を送出する。"""
    user_id: int | None = _resolve_user_id(request)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized"
        )
    return user_id

# ---------------------------------------------------------------------------
# 認証エンドポイント
# ---------------------------------------------------------------------------

@router.post("/auth/login", response_model=UserResponse)
async def login(req: LoginRequest, response: Response) -> UserResponse:
    """ユーザー名でログインする。存在しない場合は自動登録。"""
    user, error = await crud.get_or_create_user(req.username)
    if error or user is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    session_id = _create_session(user.id)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        samesite="lax",
    )
    return UserResponse(id=user.id, username=user.username)


@router.post("/auth/logout", response_model=MessageResponse)
async def logout(request: Request, response: Response) -> MessageResponse:
    """セッションを破棄してログアウトする。"""
    session_id: str | None = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id is not None:
        _sessions.pop(session_id, None)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return MessageResponse(message="Logged out")


@router.get("/auth/me", response_model=UserResponse)
async def me(user_id: int | None = Depends(get_optional_user_id)) -> UserResponse:
    """現在ログイン中のユーザー情報を返す。"""
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized"
        )
    user, error = await crud.get_user_by_id(user_id)
    if error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized"
        )
    return UserResponse(id=user.id, username=user.username)


# ---------------------------------------------------------------------------
# 投稿エンドポイント
# ---------------------------------------------------------------------------

@router.post("/posts", status_code=status.HTTP_201_CREATED, response_model=PostResponse)
async def create_post(
    req: CreatePostRequest,
    user_id: int = Depends(require_login),
) -> PostResponse:
    """新規投稿を作成する。body と image_base64 の少なくとも一方は必須。"""
    if req.body is None and req.image_base64 is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="body または image_base64 のいずれかは必須です",
        )
    post_dict, error = await crud.create_post_with_hashtags(
        user_id, req.body, req.image_base64, req.hashtags
    )
    if error or post_dict is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    return PostResponse.model_validate(post_dict)


@router.get("/posts", response_model=list[PostResponse])
async def list_posts(
    hashtag: str | None = None,
    user_id: int | None = Depends(get_optional_user_id),
) -> list[PostResponse]:
    """全投稿を新着順で返す。hashtag クエリで絞り込み可能。"""
    posts_list, error = await crud.get_posts(hashtag, user_id)
    if error or posts_list is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    return [PostResponse.model_validate(p) for p in posts_list]


@router.delete("/posts/{post_id}", response_model=MessageResponse)
async def delete_post(
    post_id: int,
    user_id: int = Depends(require_login),
) -> MessageResponse:
    """自分の投稿を削除する。"""
    post, error = await crud.get_post_by_id(post_id)
    if error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    if post.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden"
        )
    _, err = await crud.delete_post(post_id)
    if err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    return MessageResponse(message="Deleted")


# ---------------------------------------------------------------------------
# いいねエンドポイント
# ---------------------------------------------------------------------------

@router.post("/posts/{post_id}/like", response_model=LikeCountResponse)
async def like_post(
    post_id: int,
    user_id: int = Depends(require_login),
) -> LikeCountResponse:
    """投稿にいいねする。既にいいね済みの場合は 409 を返す。"""
    post, err = await crud.get_post_by_id(post_id)
    if err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    like_count, error = await crud.add_like(user_id, post_id)
    if error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    if like_count is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Already liked"
        )
    return LikeCountResponse(like_count=like_count)


@router.delete("/posts/{post_id}/like", response_model=LikeCountResponse)
async def unlike_post(
    post_id: int,
    user_id: int = Depends(require_login),
) -> LikeCountResponse:
    """投稿のいいねを取り消す。"""
    post, err = await crud.get_post_by_id(post_id)
    if err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    like_count, error = await crud.remove_like(user_id, post_id)
    if error or like_count is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    return LikeCountResponse(like_count=like_count)


# ---------------------------------------------------------------------------
# リポストエンドポイント
# ---------------------------------------------------------------------------

@router.post(
    "/posts/{post_id}/repost",
    status_code=status.HTTP_201_CREATED,
    response_model=PostResponse,
)
async def repost(
    post_id: int,
    user_id: int = Depends(require_login),
) -> PostResponse:
    """指定投稿をリポストする。"""
    post_dict, error = await crud.create_repost(user_id, post_id)
    if error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    if post_dict is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Post not found"
        )
    return PostResponse.model_validate(post_dict)


# ---------------------------------------------------------------------------
# ハッシュタグエンドポイント
# ---------------------------------------------------------------------------

@router.get("/hashtags", response_model=list[str])
async def list_hashtags() -> list[str]:
    """存在するすべてのハッシュタグ一覧を返す。"""
    tags, error = await crud.get_all_hashtags()
    if error or tags is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Server Error"
        )
    return tags


__all__: list[str] = ["router"]
