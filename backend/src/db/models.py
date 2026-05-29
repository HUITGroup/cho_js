"""モデル定義部分"""

from sqlalchemy import BigInteger, Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Users(Base):
    """ユーザーテーブル"""

    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    created_at: Mapped[Date] = mapped_column(Date, nullable=False)

class Posts(Base):
    """投稿テーブル"""

    __tablename__ = "posts"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    body: Mapped[str | None] = mapped_column(String, nullable=True)
    image_base64: Mapped[str | None] = mapped_column(String, nullable=True)
    repost_of: Mapped[int | None] = mapped_column(ForeignKey('posts.id'), nullable=True)
    created_at: Mapped[Date] = mapped_column(Date, nullable=False)

class Likes(Base):
    """いいねテーブル"""

    __tablename__ = "likes"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), nullable=False)
    created_at: Mapped[Date] = mapped_column(Date, nullable=False)

    __table_args__ = (
        UniqueConstraint('user_id', 'post_id', name='unique_like'),
    )

class Hashtags(Base):
    """ハッシュタグテーブル"""

    __tablename__ = "hashtags"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)

class PostHashtags(Base):
    """投稿とハッシュタグの中間テーブル"""

    __tablename__ = "post_hashtags"
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), primary_key=True)
    hashtag_id: Mapped[int] = mapped_column(ForeignKey('hashtags.id'), primary_key=True)
