"""DB接続設定部分"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

ABS = Path(__file__).resolve().parents[2]
load_dotenv(ABS / ".env")

POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
POSTGRES_DATABASE = os.getenv("POSTGRES_DATABASE")
POSTGRES_ADDRESS = os.getenv("POSTGRES_ADDRESS")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")

assert all([
    POSTGRES_USER,
    POSTGRES_PASSWORD,
    POSTGRES_ADDRESS,
    POSTGRES_PORT,
    POSTGRES_DATABASE
    ]), f'MySQL関連の環境変数がNoneです\n{POSTGRES_USER=}\n{POSTGRES_PASSWORD=}\n'\
        f'{POSTGRES_DATABASE=}\n{POSTGRES_ADDRESS=}\n{POSTGRES_PORT=}\n'

DATABASE_URL = (
    f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    f"@{POSTGRES_ADDRESS}:{POSTGRES_PORT}/{POSTGRES_DATABASE}"
)

engine = create_async_engine(
    DATABASE_URL,
    echo=True,
    pool_recycle=1800,
    pool_pre_ping=True,
    connect_args={'server_settings': {'client_encoding': 'UTF-8'}}
)

async_session = async_sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()

async def get_db():
    """非同期 DB セッションを yield する依存関数。"""
    async with async_session() as session:
        yield session

@asynccontextmanager
async def lifespan(app: FastAPI):
    """アプリ起動時にテーブルを作成し、終了時に DB エンジンを破棄する。"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    await engine.dispose()
