"""领域层 — 物理性质规则匹配、自然语言识别编排与本地 LLM 文本处理。

不依赖 FastAPI，也不依赖任何深度学习模型；可以脱离 Web 层单独调用。
"""

from engine.identification import IdentificationResult, identify
from engine.physical_filter import (
    DEFAULT_WEIGHTS,
    MatchResult,
    Observation,
    PhysicalFilter,
    filter_by_properties,
)

__all__ = [
    "DEFAULT_WEIGHTS",
    "IdentificationResult",
    "MatchResult",
    "Observation",
    "PhysicalFilter",
    "filter_by_properties",
    "identify",
]
