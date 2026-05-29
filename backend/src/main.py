"""FastAPI アプリケーションのエントリーポイント"""

import os

from fastapi import FastAPI, Request, status
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db.database import lifespan
from .routers import router

app = FastAPI(lifespan=lifespan)
app.include_router(router)

# allow_credentials=True の場合 allow_origins=["*"] は使用不可のため明示指定
_cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:5500")
origins: list[str] = [o.strip() for o in _cors_origins.split(",")]
origins.append(r"http://192\.168\.\d+\.\d+(:\d+)?")
origins.append("http://127.0.0.1:5500")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    """HTTPException を {"error": "..."} 形式で返す。"""
    return JSONResponse(
        content={"error": exc.detail},
        status_code=exc.status_code,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    """バリデーションエラーを {"error": "..."} 形式で返す。"""
    print(exc)
    return JSONResponse(
        content={"error": "Validation Error"},
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
    )
