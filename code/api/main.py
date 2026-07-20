"""FastAPI 入口 — 矿物识别智能体网关

启动:
    uvicorn api.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import chat, identify, minerals

app = FastAPI(
    title="Mineral-ID API",
    description="多模态矿物识别智能体 — 前端网关",
    version="0.1.0",
)

# 开发环境 CORS — 允许 Vite dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "mineral-id-api"}


app.include_router(identify.router)
app.include_router(minerals.router)
app.include_router(chat.router)
