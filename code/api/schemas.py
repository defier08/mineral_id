"""API 请求与响应模型。

输入边界全部交给 Pydantic 校验：非法值返回 422，不在业务层静默改成默认值。
静默修正会让前端拿到与提交值不一致的结果，排查问题时非常难定位。
"""

from pydantic import BaseModel, Field


class PhysicalProperties(BaseModel):
    """用户观测到的物理性质，全部可选。

    字段名与 engine.physical_filter.Observation 一一对应，服务层可以直接
    展开成 Observation，不需要再做一次字段映射。
    边界：hardness 限 0-10（莫氏硬度），specific_gravity 非负；
    列表字段默认空列表，供「未填写」与「填了空值」统一处理。
    """

    hardness: float | None = Field(default=None, ge=0, le=10)
    hardness_range: tuple[float, float] | None = None
    streak: str | None = None
    luster: str | None = None
    cleavage: str | None = None
    fracture: str | None = None
    specific_gravity: float | None = Field(default=None, ge=0)
    crystal_system: str | None = None
    crystal_habit: list[str] = Field(default_factory=list)
    color: list[str] = Field(default_factory=list)
    transparency: list[str] = Field(default_factory=list)
    reaction_to_hcl: str | None = None
    magnetism: str | None = None
    fluorescence: str | None = None


class IdentifyRequest(BaseModel):
    """统一识别请求。

    description 与 properties 至少提供一项（由路由层校验）；两者都提供时，
    以 LLM 从描述中提取的性质为底，显式填写的物理性质优先覆盖。
    边界：description 最长 2000 字，top_k 限 1-50。
    """

    description: str | None = Field(default=None, max_length=2000)
    properties: PhysicalProperties = Field(default_factory=PhysicalProperties)
    top_k: int = Field(default=10, ge=1, le=50)


class MatchResultOut(BaseModel):
    """单条规则匹配结果。

    score 为 0-1 的加权得分；matched_fields 是命中的维度名，
    details 保存每个维度的具体打分说明，供前端解释「为什么是它」。
    """

    name_zh: str
    name_en: str
    score: float
    matched_fields: list[str]
    details: dict[str, str]


class IdentifyResponse(BaseModel):
    """统一识别响应。

    extracted 与 interpretation 只在填写了描述时有值；
    response_time_ms 为服务端处理耗时，不含网络传输。
    """

    results: list[MatchResultOut]
    extracted: dict = Field(default_factory=dict)
    interpretation: str = ""
    response_time_ms: float = 0


class MineralOut(BaseModel):
    """矿物图鉴条目，字段与 MongoDB `minerals` 集合文档对齐。

    image_count 与 sample_images 由服务层根据 `mineral_images` 集合即时统计，
    不存储在矿物文档里。
    """

    name_zh: str
    name_en: str
    formula: str
    mineral_class: str
    subclass: str | None = None
    hardness_min: float | None = None
    hardness_max: float | None = None
    streak: str | None = None
    luster: str | None = None
    cleavage: str | None = None
    fracture: str | None = None
    specific_gravity_min: float | None = None
    specific_gravity_max: float | None = None
    crystal_system: str | None = None
    crystal_habit: list[str] = Field(default_factory=list)
    color_typical: list[str] = Field(default_factory=list)
    color_varieties: list[str] = Field(default_factory=list)
    transparency: list[str] = Field(default_factory=list)
    reaction_to_hcl: str | None = None
    magnetism: str | None = None
    fluorescence: str | None = None
    occurrence: list[str] = Field(default_factory=list)
    typical_paragenesis: list[str] = Field(default_factory=list)
    visual_features: list[str] = Field(default_factory=list)
    rarity: int | None = None
    description_zh: str | None = None
    key_identifiers: list[str] = Field(default_factory=list)
    source: str | None = None
    tags: list[str] = Field(default_factory=list)
    image_count: int = 0
    sample_images: list[str] = Field(default_factory=list)


class MineralListResponse(BaseModel):
    """分页列表响应。

    total 是满足筛选条件的总数（不受 limit/offset 影响），items 是当前页条目。
    """

    total: int
    items: list[MineralOut]


class ChatMessage(BaseModel):
    """单条对话消息。

    role 只允许 user / assistant，system 由服务端统一构造，不接受客户端传入；
    content 最长 10000 字。
    """

    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(default="", max_length=10000)


class ChatRequest(BaseModel):
    """多轮对话请求。

    messages 按时间正序，至少 1 条、最多 50 条；system 可选，传入时会覆盖
    默认的矿物学专家提示词（仍保留 {{CONTEXT}} 占位符替换）。
    """

    messages: list[ChatMessage] = Field(min_length=1, max_length=50)
    system: str | None = Field(default=None, max_length=5000)
