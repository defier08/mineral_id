"""Mineral-ID：基于物理性质规则匹配与本地大语言模型的矿物识别系统。

三条能力线：
  1. 规则引擎 — 物理性质软匹配（engine.identification / physical_filter）
  2. 本地 LLM — 自然语言性质提取、结果解读、多轮问答（engine.llm_client）
  3. 图鉴检索 — MongoDB 矿物资料（api.routers.minerals）
"""
