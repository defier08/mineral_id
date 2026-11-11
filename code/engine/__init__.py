"""领域层 — 本地性质抽取、物理性质规则匹配与问答编排。

不依赖 FastAPI，也不依赖任何深度学习模型；可以脱离 Web 层单独调用。
图片识别只留扩展点（image_recognition），接入自训练模型前不做推理。
"""

from engine.identification import Answer, answer
from engine.physical_filter import (
    DEFAULT_WEIGHTS,
    MatchResult,
    Observation,
    PhysicalFilter,
    filter_by_properties,
)

__all__ = [
    "DEFAULT_WEIGHTS",
    "Answer",
    "MatchResult",
    "Observation",
    "PhysicalFilter",
    "answer",
    "filter_by_properties",
]
