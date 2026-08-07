"""Pydantic 请求/响应模型 — 与前端 TypeScript 类型保持一致"""

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class MatchResultOut(BaseModel):
    """单条匹配结果"""

    name_zh: str                                            # 矿物中文名
    name_en: str                                            # 矿物英文名（主键）
    score: float                                            # 综合得分 0.0~1.0
    matched_fields: list[str] = Field(default_factory=list)      # 命中的维度名列表
    details: dict[str, str] = Field(default_factory=dict)        # 每个维度的打分说明


def _validate_top_k(v: int) -> int:
    """top_k 参数范围验证"""
    if v < 1:
        return 1
    if v > 100:
        return 100
    return v


def _validate_hardness(v: Optional[float]) -> Optional[float]:
    """硬度值范围验证（莫氏硬度 1-10）"""
    if v is None:
        return None
    if v < 0:
        return 0.0
    if v > 10:
        return 10.0
    return round(v, 1)


class PhysicalRequest(BaseModel):
    """物理性质识别请求"""

    hardness: Optional[float] = None                       # 莫氏硬度（0-10，超出自动修正）
    hardness_range: Optional[list[float]] = None           # 硬度范围 [min, max]
    streak: Optional[str] = None                           # 条痕色
    luster: Optional[str] = None                           # 光泽
    cleavage: Optional[str] = None                         # 解理
    fracture: Optional[str] = None                         # 断口
    specific_gravity: Optional[float] = None               # 比重
    crystal_system: Optional[str] = None                   # 晶系
    crystal_habit: Optional[list[str]] = None              # 晶习列表
    color: Optional[list[str]] = None                      # 颜色列表
    transparency: Optional[list[str]] = None               # 透明度列表
    reaction_to_hcl: Optional[str] = None                  # HCl 反应
    magnetism: Optional[str] = None                        # 磁性
    fluorescence: Optional[str] = None                     # 荧光
    top_k: int = 10                                        # 返回前 K 个结果（1-100）

    @field_validator("top_k")
    @classmethod
    def validate_top_k(cls, v: int) -> int:
        return _validate_top_k(v)

    @field_validator("hardness")
    @classmethod
    def validate_hardness(cls, v: Optional[float]) -> Optional[float]:
        return _validate_hardness(v)

    @field_validator("hardness_range")
    @classmethod
    def validate_hardness_range(cls, v: Optional[list[float]]) -> Optional[list[float]]:
        if v is None or len(v) != 2:
            return None
        # 确保范围有序
        min_v, max_v = sorted([_validate_hardness(v[0]), _validate_hardness(v[1])])
        return [min_v, max_v]


class NLRequest(BaseModel):
    """自然语言识别请求"""

    description: str = Field(..., min_length=1, max_length=2000)  # 用户自然语言描述
    top_k: int = 10                                               # 返回前 K 个结果（1-100）

    @field_validator("top_k")
    @classmethod
    def validate_top_k(cls, v: int) -> int:
        return _validate_top_k(v)


class NLResponse(BaseModel):
    results: list[MatchResultOut]    # 匹配结果列表
    extracted: dict                  # LLM 从描述中提取的物理性质
    interpretation: str              # LLM 对识别结果的解读说明


class PhysicalResponse(BaseModel):
    """物理性质识别响应"""
    results: list[MatchResultOut]    # 匹配结果列表


class MineralOut(BaseModel):
    """矿物图鉴条目"""

    name_zh: str                                                       # 中文名
    name_en: str                                                       # 英文名（主键）
    formula: str                                                       # 化学式
    mineral_class: str                                                 # 矿物大类（如硅酸盐）
    subclass: Optional[str] = None                                     # 子类
    hardness_min: Optional[float] = None                               # 莫氏硬度下限
    hardness_max: Optional[float] = None                               # 莫氏硬度上限
    streak: Optional[str] = None                                       # 条痕色
    luster: Optional[str] = None                                       # 光泽
    cleavage: Optional[str] = None                                     # 解理
    fracture: Optional[str] = None                                     # 断口
    specific_gravity_min: Optional[float] = None                       # 比重下限
    specific_gravity_max: Optional[float] = None                       # 比重上限
    crystal_system: Optional[str] = None                               # 晶系
    crystal_habit: list[str] = Field(default_factory=list)             # 晶习列表
    color_typical: list[str] = Field(default_factory=list)             # 典型颜色
    color_varieties: list[str] = Field(default_factory=list)           # 变种颜色
    transparency: list[str] = Field(default_factory=list)             # 透明度
    reaction_to_hcl: Optional[str] = None                              # HCl 反应
    magnetism: Optional[str] = None                                    # 磁性
    fluorescence: Optional[str] = None                                 # 荧光
    occurrence: list[str] = Field(default_factory=list)               # 产状
    typical_paragenesis: list[str] = Field(default_factory=list)       # 典型共生矿物
    visual_features: list[str] = Field(default_factory=list)           # 视觉特征
    rarity: Optional[int] = None                                       # 稀有度等级
    description_zh: Optional[str] = None                               # 中文描述
    key_identifiers: list[str] = Field(default_factory=list)           # 关键鉴定特征
    source: Optional[str] = None                                       # 数据来源
    tags: list[str] = Field(default_factory=list)                      # 标签
    image_count: int = 0                                               # 图片总数
    sample_images: list[str] = Field(default_factory=list)             # 示例图 URL（最多 3 张主图）


class MineralListResponse(BaseModel):
    total: int                  # 匹配总数
    items: list[MineralOut]     # 当前页矿物列表


class ChatMessage(BaseModel):
    """聊天消息（单条）— 支持图片"""

    role: str = Field(..., description="system | user | assistant")     # 角色
    content: str = Field(default="", max_length=10000)                  # 文本内容（最大 1 万字符）
    image: Optional[str] = Field(default=None, max_length=10_000_000)   # base64 图片（最大约 7.5MB 原图）

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ("system", "user", "assistant"):
            return "user"  # 降级为默认角色
        return v


class ChatRequest(BaseModel):
    """聊天请求 — 支持多轮历史 + 图片"""

    messages: list[ChatMessage] = Field(..., min_length=1, max_length=50)  # 消息列表（1-50 条）
    system: Optional[str] = Field(default=None, max_length=5000)           # 系统提示词


class PropertyValue(BaseModel):
    """单个物理性质值"""
    value: str | float | list[str] | None = None    # 属性值（单值/数组/空）
    confidence: str = "estimated"                   # 置信度: measured / observed / estimated

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: str) -> str:
        if v not in ("measured", "observed", "estimated"):
            return "estimated"
        return v


class IdentifyRequest(BaseModel):
    """统一识别请求 — 设计文稿 v4.0 API"""

    image: Optional[str] = Field(default=None, max_length=10_000_000)   # base64 图片（最大约 7.5MB 原图）
    spectrum: Optional[str] = Field(default=None, max_length=1_000_000) # 光谱 CSV 文本（最大 1MB）
    coordinates: Optional[list[float]] = Field(default=None, max_length=2)  # [经度, 纬度]
    properties: dict[str, PropertyValue] = Field(default_factory=dict)  # 物理性质字典
    mode: str = "guided"  # 模式: guided(引导) / expert(专家) / simple(简易)
    top_k: int = 10       # 返回前 K 个结果（1-100）

    @field_validator("top_k")
    @classmethod
    def validate_top_k(cls, v: int) -> int:
        return _validate_top_k(v)

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        if v not in ("guided", "expert", "simple"):
            return "guided"
        return v

    @field_validator("coordinates")
    @classmethod
    def validate_coordinates(cls, v: Optional[list[float]]) -> Optional[list[float]]:
        if v is None:
            return None
        if len(v) != 2:
            return None
        # 经度 [-180, 180], 纬度 [-90, 90]
        lon, lat = v
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            return None
        return [round(lon, 6), round(lat, 6)]   # 保留 6 位小数


class PipelineStageOut(BaseModel):
    """管道阶段输出"""
    stage: str                                   # 阶段名
    input_count: int                             # 输入候选数
    output_count: int                            # 输出候选数
    excluded_count: int                          # 排除候选数
    details: dict = Field(default_factory=dict)  # 阶段详情
    elapsed_ms: float = 0.0                      # 阶段耗时（毫秒）


class CandidateOut(BaseModel):
    """识别候选结果"""
    rank: int                                    # 排名（从 1 开始）
    name_zh: str                                 # 中文名
    name_en: str                                 # 英文名
    formula: str                                 # 化学式
    mineral_class: str                           # 矿物大类
    confidence: float                            # 置信度 0.0~1.0
    pipeline: dict = Field(default_factory=dict) # 各阶段执行情况


class IdentifyResponse(BaseModel):
    """统一识别响应 — 设计文稿 v4.0 API"""

    session_id: str                                                    # 会话 ID（8 位 UUID 前缀）
    candidates: list[CandidateOut]                                     # 候选矿物列表（已排序）
    excluded: list[dict] = Field(default_factory=list)                 # 被排除矿物及原因
    stages: list[PipelineStageOut] = Field(default_factory=list)       # 各阶段执行详情
    next_action: Optional[dict] = None                                 # 下一步建议
    response_time_ms: float = 0.0                                      # 端到端耗时（毫秒）
