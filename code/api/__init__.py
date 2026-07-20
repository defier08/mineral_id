"""FastAPI 网关 — 矿物识别智能体前端 API

提供两条通道:
- /api/identify/*    复用 engine 模块（物理性质 / 自然语言）
- /api/minerals/*    从 MongoDB 异步读取矿物图鉴数据
"""
