"""领域层 — 本地性质抽取、物理性质规则匹配与问答编排。

不依赖 FastAPI，也不依赖任何深度学习模型；可以脱离 Web 层单独调用。
矿物文档由 mineral_repository 统一读取；图片识别通过 HTTP 调用独立模型服务。
"""

# 子模块直接使用具体路径导入（如 engine.identification.answer），此处不堆砌 re-export。
