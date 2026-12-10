"""问答领域逻辑：自然语言提问 → 打分候选 + 一句话结论。

这一层全程不调用 LLM，也不依赖 FastAPI 或 Pydantic，因此可在几百毫秒内
给出结构化结果。文字解读是独立的可选步骤，由 API 层另行流式追加。

    description → 本地性质抽取 → Observation → 规则引擎打分 → 候选列表
"""

from dataclasses import dataclass

from engine.mineral_repository import load_minerals
from engine.physical_filter import MatchResult, Observation, PhysicalFilter
from engine.property_extractor import extract_properties

# 只把 Observation 声明过的字段传进去，避免抽取器新增字段时构造失败
OBSERVATION_FIELDS = (
    "hardness", "hardness_range", "streak", "luster", "cleavage", "fracture",
    "specific_gravity", "crystal_system", "crystal_habit", "color",
    "transparency", "reaction_to_hcl", "magnetism", "fluorescence",
)

FIELD_LABELS = {
    "hardness": "硬度", "streak": "条痕", "luster": "光泽",
    "specific_gravity": "比重", "crystal_system": "晶系",
    "color": "颜色", "crystal_habit": "晶习", "transparency": "透明度",
    "key_identifiers": "鉴定特征", "cleavage": "解理",
}


@dataclass
class Answer:
    """一次问答的规则侧结果。"""

    extracted: dict
    results: list[MatchResult]
    summary: str


# 把抽取结果转成观测对象。
#
# 参数:
#     extracted: 「字段名 → 值」字典，键来自 property_extractor。
# 返回:
#     Observation；未提及的字段保持默认值（None / 空列表），打分时自动跳过。
def _to_observation(extracted: dict) -> Observation:
    values = {name: extracted[name] for name in OBSERVATION_FIELDS if name in extracted}
    return Observation(**values)


# 用模板把匹配结果写成一句话，不调用模型。
#
# 参数:
#     results: 按得分降序的候选列表，可为空。
# 返回:
#     中文结论文本；无结果时给出可操作的补充建议，Top-1 与 Top-2 接近时
#     提示需要补测，避免把不确定的结果说成定论。
def summarize(results: list[MatchResult]) -> str:
    if not results:
        return "没匹配到符合这些性质的矿物。可以补充硬度、条痕、光泽或颜色再试一次。"

    top = results[0]
    fields = "、".join(FIELD_LABELS.get(name, name) for name in top.matched_fields) or "无明显命中维度"
    text = f"最可能是{top.name_zh}（{top.name_en}），得分 {top.score:.2f}，命中{fields}。"

    if len(results) > 1:
        gap = top.score - results[1].score
        if gap > 0.2:
            text += f" 领先第 2 名 {results[1].name_zh} {gap:.2f} 分，置信度较高。"
        else:
            text += f" 与第 2 名 {results[1].name_zh} 接近，建议再补测一项性质。"
    return text


# 执行一次快速问答的规则侧计算。
#
# 参数:
#     question: 用户提问或外观描述。
#     top_k: 返回候选数量，由 PhysicalFilter 限制在 1-100。
# 返回:
#     Answer，含抽取到的性质、按得分降序的候选与模板化结论。
#     提问里没有任何可打分性质时 results 为空，由 API 层改走名称检索。
def answer(question: str, top_k: int = 5) -> Answer:
    extracted = extract_properties(question)
    observation = _to_observation(extracted)
    results = PhysicalFilter(load_minerals()).match(observation, top_k=top_k)
    return Answer(extracted=extracted, results=results, summary=summarize(results))
