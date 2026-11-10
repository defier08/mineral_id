"""识别领域逻辑：把观测性质与自然语言描述变成排序后的候选矿物。

本模块是识别能力的唯一入口，不依赖 FastAPI 或 Pydantic，命令行 demo、
API 服务与未来的批处理都调用同一个 identify()。流程只有三步：

    description → LLM 提取性质 ┐
                              ├→ Observation → 规则引擎打分 → 候选列表
    表单填写的性质（优先）    ┘

结果再由 LLM 转成白话解读。规则权重、数据库访问封装在 physical_filter 里，
LLM 调用封装在 llm_client 里，本模块只负责编排。
"""

from dataclasses import dataclass, field

from engine.nl_identify import extract_properties, interpret_results
from engine.physical_filter import MatchResult, Observation, PhysicalFilter

# 与 Observation 字段一一对应；build_observation 只处理这些键，
# LLM 提取出的额外字段会被自然忽略
OBSERVATION_FIELDS = (
    "hardness", "hardness_range", "streak", "luster", "cleavage", "fracture",
    "specific_gravity", "crystal_system", "crystal_habit", "color",
    "transparency", "reaction_to_hcl", "magnetism", "fluorescence",
)
LIST_FIELDS = frozenset({"crystal_habit", "color", "transparency"})
NUMBER_FIELDS = frozenset({"hardness", "specific_gravity"})


@dataclass
class IdentificationResult:
    """一次识别的完整结果。

    results: 按得分降序的候选矿物，最多 top_k 条。
    extracted: LLM 从描述中提取的性质字典；纯规则识别时为空字典。
    interpretation: LLM 对 Top-3 的白话解读；纯规则识别时为空串。
    """

    results: list[MatchResult]
    extracted: dict = field(default_factory=dict)
    interpretation: str = ""


def provided(value: object) -> bool:
    """判断某个值算不算「用户填了」，用于决定 LLM 提取值能否覆盖。

    参数:
        value: 待检查的值，可能来自表单或 LLM 输出。
    返回:
        None、空字符串、空列表/元组返回 False，其余返回 True。
        数字 0 是有效观测值（如硬度 0），必须保留。
    """
    if value is None:
        return False
    if isinstance(value, (str, list, tuple)):
        return len(value) > 0
    return True


def _coerce(field_name: str, value: object) -> object:
    """把 LLM 返回的自由格式值收敛成 Observation 声明的类型。

    参数:
        field_name: OBSERVATION_FIELDS 中的字段名，决定目标类型。
        value: LLM 输出的原始值，可能是字符串、列表、数字或 null。
    返回:
        符合该字段声明类型的值；类型不符时返回 None（列表字段返回空列表）。
        LLM 偶尔把列表写成字符串、把数字写成 null，这里统一处理一次，
        后续的打分函数就能只关心业务规则。
    """
    if value is None:
        return [] if field_name in LIST_FIELDS else None

    if field_name == "hardness_range":
        return tuple(value) if isinstance(value, (list, tuple)) and len(value) == 2 else None

    if field_name in LIST_FIELDS:
        return value if isinstance(value, list) else []

    if field_name in NUMBER_FIELDS:
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    return value if isinstance(value, str) else None


def build_observation(extracted: dict, explicit: dict) -> Observation:
    """合并两类输入，生成规则引擎需要的观测对象。

    参数:
        extracted: LLM 从描述里提取的「字段名 → 值」字典。
        explicit: 表单显式填写的「字段名 → 值」字典；空列表/空串视为未填。
    返回:
        Observation，所有字段都有值（未提供的为 None 或空列表）。
        冲突时以 explicit 为准，因为用户亲手测过的数据比模型推断更可靠。
    """
    values = {}
    for name in OBSERVATION_FIELDS:
        from_user = explicit.get(name)
        values[name] = from_user if provided(from_user) else _coerce(name, extracted.get(name))
    return Observation(**values)


def identify(
    explicit: dict | None = None,
    description: str = "",
    top_k: int = 10,
) -> IdentificationResult:
    """执行一次识别。

    参数:
        explicit: 表单显式填写的「字段名 → 值」扁平字典，可为 None。
        description: 中文自然语言描述；为空时跳过所有 LLM 调用，
            识别退化为一次纯规则匹配，离线也能跑。
        top_k: 返回候选数量，由 PhysicalFilter 限制在 1-100。
    返回:
        IdentificationResult，含候选列表、提取性质与解读文本。
        description 为空时后两者为空字典/空串。
    """
    description = description.strip()
    extracted = extract_properties(description) if description else {}
    observation = build_observation(extracted, explicit or {})
    results = PhysicalFilter().match(observation, top_k=top_k)
    interpretation = interpret_results(description, results, extracted) if description else ""
    return IdentificationResult(results=results, extracted=extracted, interpretation=interpretation)
