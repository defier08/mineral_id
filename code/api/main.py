"""FastAPI 入口

启动：
    uvicorn api.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import ask, minerals

app = FastAPI(
    title="Mineral-ID API",
    description="单对话框矿物问答：本地规则匹配给出候选，本地大模型按需解读",
    version="0.3.0",
)

# 只允许 Vite 开发服务器跨源；生产环境应把 allow_origins 换成具体域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    """健康检查，供监控探活与负载均衡轮询。

    返回:
        固定为 `{"status": "ok", "service": "mineral-id-api"}`。
    """
    return {"status": "ok", "service": "mineral-id-api"}


app.include_router(ask.router)
app.include_router(minerals.router)
app.include_router(minerals.image_router)
