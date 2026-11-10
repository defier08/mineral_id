"""自然语言识别：描述 → LLM 提取性质 → 结构化性质；结果 → LLM 解读。

本模块只负责「文本 ↔ 性质」的转换，不做数据库查询、不做打分。
匹配由 physical_filter 完成，编排由 engine.identification 负责。
"""

import json

from engine.llm_client import chat, chat_json
from engine.physical_filter import MatchResult

# 提示词里把俗称换算成硬度区间，LLM 才能从「刀能划动」推出数值
EXTRACT_SYSTEM = """你是一个矿物学专家助手。用户会用中文描述一块矿物的外观和物理性质。
请从描述中提取以下字段，输出一个 JSON 对象。未知字段填 null。

字段说明:
- hardness: 莫氏硬度数值，如 7.0。"刀能划动"表示 < 5.5，"刀划不动"表示 > 5.5，"指甲能划动"表示 < 2.5
- hardness_range: [min, max]，如"硬度5到6" → [5.0, 6.0]
- streak: 条痕颜色，如 "white", "gray", "greenish black"
- luster: 光泽，如 "vitreous", "metallic", "pearly", "greasy", "dull"
- cleavage: 解理描述，如 "perfect basal"
- fracture: 断口，如 "conchoidal", "uneven"
- specific_gravity: 比重数值，通常 2-8
- crystal_system: 晶系
- color: 颜色列表，如 ["dark green", "black"]
- crystal_habit: 晶习列表，如 ["prismatic", "granular"]
- transparency: 透明度列表

只输出一个 JSON 对象，键名用英文，值用英文小写。"""

INTERPRET_SYSTEM = """你是一个矿物学专家。用户用规则引擎查询了矿物数据库，请用通俗中文解读结果。

要点:
1. 解释排名第一的矿物为什么最匹配（列出命中的关键性质）
2. 若 Top-1 与 Top-2 分差 > 0.2，说明置信度较高；若 Top-2、Top-3 接近，说明还需更多测试
3. 给出一条能区分 Top-1 与 Top-2 的下一步测试建议
4. 口语化，像老师在教学生；3-5 句话。"""


def extract_properties(description: str) -> dict:
    """让 LLM 把自由描述提取成结构化物理性质。

    参数:
        description: 用户的中文描述，如「暗绿色长柱状，刀能划动，条痕白色」。
    返回:
        「字段名 → 值」的 JSON 字典，未知字段为 null。
        由 chat_json 保证返回合法 JSON 对象；解析失败会重试后抛 ValueError。
    """
    return chat_json(description, system=EXTRACT_SYSTEM)


def interpret_results(description: str, results: list[MatchResult], extracted: dict) -> str:
    """让 LLM 用白话解释规则引擎给出的 Top-3。

    参数:
        description: 用户原始描述，用于让解读贴合提问情境。
        results: 按得分降序的候选列表，只取前 3 条。
        extracted: 已从描述中提取出的性质，作为解读的依据一并附上。
    返回:
        3-5 句中文解读文本；候选列表为空时仍会请求模型，由模型说明无从判断。
    """
    top3 = [
        f"  {i}. {r.name_zh} ({r.name_en}) — 得分 {r.score:.3f} — 命中: {', '.join(r.matched_fields)}"
        for i, r in enumerate(results[:3], 1)
    ]
    prompt = (
        f"用户描述: {description}\n\n"
        f"提取的性质: {json.dumps(extracted, ensure_ascii=False)}\n\n"
        f"规则引擎匹配结果 Top-3:\n{chr(10).join(top3)}\n\n"
        "请用通俗中文解读这些结果。"
    )
    return chat(prompt, system=INTERPRET_SYSTEM)
