"""跨通道共享类型 — 所有通道和融合引擎使用同一套数据结构

设计原则:
  - ChannelResult 通道无关，任何通道输出统一格式
  - FusionInput 汇集所有可用通道的原始输入
  - 通道缺失时对应字段为 None，融合引擎自动跳过
"""

from dataclasses import dataclass, field
from engine.physical_filter import Observation  # 规则通道的输入类型，复用


@dataclass
class ChannelResult:
    """单个通道的 Top-K 输出，通道无关

    所有通道必须输出此格式，融合引擎才能统一处理。
    """

    mineral_name_en: str
    mineral_name_zh: str
    score: float  # 通道内归一化分数 [0.0, 1.0]
    channel: str  # "visual" | "physical" | "spectral" | "gnn"
    rank: int = 1  # 通道内排名
    evidence: dict = field(default_factory=dict)
    # 通道专属证据示例:
    #   视觉: {"visual_score": 0.92, "model": "siglip2+dino+xception"}
    #   规则: {"matched_fields": ["hardness","streak"], "hardness_overlap": 1.0}
    #   光谱: {"cosine_sim": 0.87, "pearson_r": 0.91, "peak_jaccard": 0.65}
    #   GNN : {"gnn_confidence": 0.82, "model": "GAT-k5"}


@dataclass
class FusionInput:
    """融合引擎的输入 — 汇集所有可用通道的原始数据

    哪个通道没有数据就填 None，融合引擎自动跳过并重分配权重。
    """

    image: bytes | None = None  # 视觉通道: JPEG/PNG 字节
    properties: Observation | None = None  # 规则通道: 物理性质
    spectrum: tuple | None = None  # 光谱通道: (wavenumbers, intensities) numpy arrays
    spectrum_type: str | None = None  # "raman" | "vnir_swir" | "thermal"
    coordinates: tuple[float, float] | None = None  # GNN通道: (lon, lat)


@dataclass
class FusionResult:
    """融合引擎的最终输出"""

    candidates: list[dict] = field(default_factory=list)
    # 每个 candidate: {
    #     "rank": 1,
    #     "mineral_name_zh": "石英",
    #     "mineral_name_en": "Quartz",
    #     "fused_score": 0.88,
    #     "channel_scores": {"visual": 0.92, "physical": 0.85},
    #     "active_channels": ["visual", "physical"],
    #     "verdict": "visual_physical_agree"
    # }

    rock_type: dict | None = None  # 岩石类型推断结果（如有）
    excluded: list[dict] = field(default_factory=list)  # 被规则通道否决的候选项
    confidence: float = 0.0  # 整体置信度
    response_time_ms: float = 0.0


@dataclass
class IdentifyRequest:
    """API / CLI 统一请求格式 — 对应 POST /api/v1/identify"""

    session_id: str = ""
    image_base64: str | None = None  # base64 编码的图片
    properties: Observation | None = None  # 物理性质
    spectrum_csv: str | None = None  # 光谱数据（CSV 文本）
    spectrum_type: str | None = None
    coordinates: tuple[float, float] | None = None
    mode: str = "guided"  # "guided" | "expert" | "simple"


# ---- 通道权重（设计文档 v3.1） ----

DEFAULT_CHANNEL_WEIGHTS = {
    "visual": 0.35,
    "physical": 0.35,
    "spectral": 0.20,
    "gnn": 0.10,
}


def redistribute_weights(available_channels: list[str]) -> dict[str, float]:
    """当某些通道不可用时，将其权重按比例重新分配给可用通道

    Example
    -------
    >>> redistribute_weights(["visual", "physical"])
    {"visual": 0.50, "physical": 0.50}
    """
    if not available_channels:
        return {}

    total = sum(DEFAULT_CHANNEL_WEIGHTS.get(c, 0.0) for c in available_channels)
    if total == 0:
        return {}

    return {c: DEFAULT_CHANNEL_WEIGHTS.get(c, 0.0) / total for c in available_channels}
