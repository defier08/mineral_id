"""Mineral-ID：单对话框矿物问答系统。

能力线：
  1. 本地规则问答 — 性质抽取 + 加权打分，毫秒级给出候选（engine.identification）
  2. 按需 LLM 解读 — Ollama 流式白话解释（infra.llm_client）
  3. 图鉴检索 — MongoDB 矿物资料（api.routers.minerals）
  4. 图片识别 — HTTP 调用自训练 Xception 分类服务，光谱数据只定契约（infra.image_recognition）
  5. ReAct 智能体 — 模型自主选择工具并执行（agent.loop）
"""
