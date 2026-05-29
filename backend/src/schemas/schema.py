from pydantic import BaseModel


class LoginRequest(BaseModel):
    """ログインリクエスト"""

    username: str


class CreatePostRequest(BaseModel):
    """投稿作成リクエスト"""

    username: str
    body: str | None = None
    image_base64: str | None = None
    hashtags: list[str] = []

class LikeRepostRequest(BaseModel):
    username: str
    post_id: int

class UserResponse(BaseModel):
    """ユーザー情報レスポンス"""

    id: int
    username: str


class RepostOfResponse(BaseModel):
    """リポスト元投稿の概要"""

    id: int
    username: str
    body: str | None = None
    image_base64: str | None = None
    created_at: str


class PostResponse(BaseModel):
    """投稿レスポンス"""

    id: int
    user_id: int
    username: str
    body: str | None = None
    image_base64: str | None = None
    hashtags: list[str]
    like_count: int
    liked_by_me: bool
    repost_of: RepostOfResponse | None = None
    created_at: str


class LikeCountResponse(BaseModel):
    """いいね数レスポンス"""

    like_count: int


class MessageResponse(BaseModel):
    """汎用メッセージレスポンス"""

    message: str
