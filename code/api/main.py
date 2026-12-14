"""FastAPI 入口

启动：
    uvicorn api.main:app --host 127.0.0.1 --port 8001
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import agent, ask, minerals

app = FastAPI(
    title="Mineral-ID API",
    description="单对话框矿物问答：本地规则匹配给出候选，本地大模型按需解读",
    version="0.3.0",
)

# 正常开发经 Vite proxy 同源转发；这里兼容 5173 直连调试，生产环境换成具体域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 健康检查，供监控探活与负载均衡轮询。
#
# 返回:
#     固定为 `{"status": "ok", "service": "mineral-id-api"}`。
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "mineral-id-api"}


app.include_router(ask.router) # 问答路由
app.include_router(agent.router)
app.include_router(minerals.router)
app.include_router(minerals.image_router)
