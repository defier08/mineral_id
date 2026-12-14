"""领域层 — 性质抽取、规则打分、资料检索与问答编排。

只做纯计算：不依赖 FastAPI，也不直接发生 I/O；数据库、模型服务、
磁盘读取统一走 infra/。因此可以在命令行或测试中单独调用。
"""

# 子模块直接使用具体路径导入（如 engine.identification.answer），此处不堆砌 re-export。
