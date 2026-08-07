"""FastAPI 入口 — 矿物识别智能体网关

启动:
    uvicorn api.main:app --reload --port 8000

应用结构:
    1. 创建 FastAPI 实例，配置 OpenAPI 元信息
    2. 注入 CORS 中间件（允许 Vite 开发服务器跨源请求）
    3. 注册健康检查端点 /api/health
    4. 挂载三个业务路由模块: identify / minerals / chat
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import chat, identify, minerals

# 初始化 FastAPI 应用实例
app = FastAPI(
    title="Mineral-ID API",
    description="多模态矿物识别智能体 — 前端网关",
    version="0.1.0",
)

# ============================================================
# CORS 中间件配置
# 允许 Vite 开发服务器 (端口 5173) 发送跨源请求到后端 (端口 8000)
# 响应中自动添加 Access-Control-Allow-* 头，浏览器据此放行请求
# 生产环境应替换 allow_origins 为具体域名而非通配符 *
# ============================================================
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
    """健康检查端点 — 用于监控服务和负载均衡探活"""
    return {"status": "ok", "service": "mineral-id-api"}


# 注册业务路由（见 routers/ 目录）
app.include_router(identify.router)   # /api/identify/*  — 矿物识别
app.include_router(minerals.router)   # /api/minerals/* — 矿物图鉴
app.include_router(minerals.image_router)  # /api/mineral-image/* — 矿物示例图
app.include_router(chat.router)       # /api/chat/*     — AI 对话
