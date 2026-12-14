"""API 请求与响应模型。

问答接口刻意不暴露任何匹配参数：用户只给一句提问（可附图片与光谱数据），
性质抽取、权重与返回条数都由服务端决定，前端无需任何设置。
"""

from pydantic import BaseModel, Field


class ImageAttachment(BaseModel):
    """图片附件，为自训练识别模型预留的数据通道。

    data 是可选的 base64（允许 `data:image/...;base64,` 前缀）；
    模型接入前只用于上传与预览，服务端不会伪造识别结果。
    """

    name: str = Field(max_length=200)
    mime: str = Field(default="image/jpeg", max_length=80)
    size: int = Field(default=0, ge=0)
    data: str | None = Field(default=None, max_length=8_000_000)


class SpectrumData(BaseModel):
    """光谱数据契约（预留）。

    字段形状先定好，后端当前只接收、不解析、不参与匹配；
    接入光谱分析时无需改动消息协议。
    """

    format: str = Field(default="csv", max_length=20)
    filename: str | None = None
    wavelengths: list[float] = Field(default_factory=list)
    intensities: list[float] = Field(default_factory=list)


class ChatMessage(BaseModel):
    """对话历史中的一条消息，供可选的文字解读保持上下文。"""

    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(default="", max_length=10000)


class AskRequest(BaseModel):
    """一次快速问答请求。"""

    question: str = Field(min_length=1, max_length=2000) # 提问内容
    images: list[ImageAttachment] = Field(default_factory=list, max_length=5) # 图片附件
    spectrum: SpectrumData | None = None # 光谱数据


class CandidateOut(BaseModel):
    """规则匹配得到的单条候选。"""

    name_zh: str
    name_en: str
    score: float
    matched_fields: list[str]
    details: dict[str, str]


class ReferenceOut(BaseModel):
    """名称或关键词检索到的矿物资料摘要。"""

    name_zh: str
    name_en: str
    formula: str
    mineral_class: str
    crystal_system: str
    streak: str
    luster: str
    hardness_min: float | None = None
    hardness_max: float | None = None


class ImagePredictionOut(BaseModel):
    """单张图片的识别结果。"""

    label: str
    confidence: float


class ImageStatusOut(BaseModel):
    """本轮图片识别能力状态。"""

    attached: int
    available: bool
    message: str
    predictions: list[ImagePredictionOut] = Field(default_factory=list)


class AskResponse(BaseModel):
    """一次快速问答的完整结果。

    source 为 `rules` 时 candidates 有值（提问里抽到了可打分性质）；
    为 `lookup` 时 references 有值（对比型提问，只检索到相关资料）。
    """

    question: str
    source: str
    extracted: dict = Field(default_factory=dict)
    summary: str
    candidates: list[CandidateOut] = Field(default_factory=list)
    references: list[ReferenceOut] = Field(default_factory=list)
    # 来自矿物库的 Top-3 知识卡：对话框取第 1 张，侧边栏展示全部 3 张
    knowledge_cards: list[ReferenceOut] = Field(default_factory=list)
    images: ImageStatusOut
    spectrum_received: bool = False
    response_time_ms: float = 0


class ExplainRequest(BaseModel):
    """流式文字解读请求，由用户在结果卡上主动触发。"""

    question: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=10)


class AgentChatRequest(BaseModel):
    """ReAct 智能体对话请求：当前提问与之前的对话，工具调用由模型自行决定。"""

    query: str = Field(min_length=1, max_length=2000)  # 当前提问
    user_id: str = Field(default="default", max_length=64)  # 预留的多用户标识
    # 之前的对话，按时间正序；不传时模型只能看到当前这一句提问
    history: list[ChatMessage] = Field(default_factory=list, max_length=10)
    # 本次上传的图片；data 为 base64，进入 recognize_image 工具，不直接交给大模型
    images: list[ImageAttachment] = Field(default_factory=list, max_length=5)


class AgentToolStep(BaseModel):
    """一次工具调用的审计记录。"""

    step: int  # 发生在第几轮循环
    trace_id: str  # 同一次会话共享的追踪号
    tool: str  # 工具名
    args: dict = Field(default_factory=dict)  # 实际入参
    ok: bool  # 是否执行成功


class AgentThought(BaseModel):
    """调用工具前模型写下的一句思路，按 step 对应到具体轮次。"""

    step: int  # 发生在第几轮循环
    text: str  # 模型的原话


class AgentChatResponse(BaseModel):
    """ReAct 会话结果：答案 + 完整工具流水，便于前端展示与排查。

    status 取值：ok 正常结束 / max_loop 达到轮次上限 / need_confirm 等待人工确认
    """

    status: str
    answer: str
    trace_id: str
    skill: str
    tool_history: list[AgentToolStep] = Field(default_factory=list)
    # 每轮工具调用前模型写的思路，与 tool_history 按 step 对齐
    thoughts: list[AgentThought] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    reflect_notes: list[str] = Field(default_factory=list)
    minerals: list[ReferenceOut] = Field(default_factory=list)
    pending_tool: str | None = None
    pending_args: dict = Field(default_factory=dict)


class MineralImagesResponse(BaseModel):
    """某个矿物的图片分页：total 是该矿物的图片总数，images 是当前一段的 URL。"""

    name_en: str
    total: int
    images: list[str] = Field(default_factory=list)
    has_more: bool = False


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
    # 与 color_typical 一一对应的十六进制色值，前端色点直接取用
    color_swatches: list[str] = Field(default_factory=list)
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
    # 变种单独成卡：物性继承母体，但名称与图片独立，卡片上要标明母体
    is_variety: bool = False
    variety_of: str | None = None


class MineralListResponse(BaseModel):
    """分页列表响应。

    total 是满足筛选条件的总数（不受 limit/offset 影响），items 是当前页条目。
    """

    total: int
    items: list[MineralOut]
