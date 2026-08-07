"""自然语言鉴定管线 — NL 描述 → LLM提取 → 规则匹配 → LLM解读

用法:
    from engine.nl_identify import identify_nl
    results, interpretation = identify_nl("暗绿色长柱状，刀能划动，条痕白色")
"""

import json

from engine.llm_client import chat, chat_json
from engine.physical_filter import PhysicalFilter, Observation

EXTRACT_SYSTEM = """你是一个矿物学专家助手。用户会用中文描述一块矿物的外观和物理性质。
请从描述中提取以下字段，输出一个 JSON 对象。未知字段填 null。

字段说明:
- hardness: 莫氏硬度数值，如 7.0。如果用户说"刀能划动"说明硬度 < 5.5，"刀划不动"说明 > 5.5，"指甲能划动"说明 < 2.5
- hardness_range: [min, max] 如果描述的是范围，如"硬度5到6" → [5.0, 6.0]
- streak: 条痕颜色，如 "white", "gray", "greenish black"
- luster: 光泽，如 "vitreous"(玻璃光泽), "metallic"(金属光泽), "pearly"(珍珠光泽), "greasy"(油脂光泽), "dull"(土状光泽)
- cleavage: 解理描述，如 "perfect basal", "good {110}~87 degrees"
- fracture: 断口，如 "conchoidal"(贝壳状), "uneven"(不平坦)
- specific_gravity: 比重数值，通常 2-8，如 2.65
- crystal_system: 晶系
- color: 颜色列表，如 ["dark green", "black"]
- crystal_habit: 晶习列表，如 ["prismatic", "granular"]
- transparency: 透明度列表

输出要求: 只输出一个 JSON 对象，键名必须用英文（如上），值用英文小写。"""


INTERPRET_SYSTEM = """你是一个矿物学专家。用户用规则引擎查询了矿物数据库，你需要用通俗的中文解读结果。

解读要点:
1. 解释为什么排名第一的矿物最匹配（列出命中的关键性质）
2. 如果有明显断层（Top-1与Top-2分差 > 0.2），说明置信度较高
3. 如果Top-2和Top-3之间分差小，说明需要更多测试来区分
4. 如果能给出区分Top-1和Top-2的下一步测试建议，加分
5. 用口语化中文，像老师在教学生，不要学术论文腔

输出长度: 3-5 句话。"""


def extract_properties(description: str) -> dict:
    """从自然语言描述中提取物理性质"""
    return chat_json(description, system=EXTRACT_SYSTEM)


def interpret_results(description: str, results: list, extracted: dict) -> str:
    """LLM 解读匹配结果"""
    # 构建 Top-3 摘要
    top3 = []                          # Top-3 结果文本列表
    for i, r in enumerate(results[:3], 1):
        top3.append(
            f"  {i}. {r.name_zh} ({r.name_en}) — 得分 {r.score:.3f} — 命中: {', '.join(r.matched_fields)}"
        )

    prompt = f"""用户描述: {description}

LLM 提取的性质: {json.dumps(extracted, ensure_ascii=False)}

规则引擎匹配结果 Top-3:
{chr(10).join(top3)}

请用通俗中文解读这些结果。"""

    return chat(prompt, system=INTERPRET_SYSTEM)


def identify_nl(description: str, top_k: int = 10) -> tuple[list, dict, str]:
    """自然语言鉴定完整管线

    Returns
    -------
    results : list[MatchResult]
        排名结果
    extracted : dict
        LLM 提取的物理性质
    interpretation : str
        LLM 白话解读
    """
    # ① LLM 提取
    print("  (LLM 正在提取物理性质...)")
    extracted = extract_properties(description)    # LLM 提取的物理性质字典
    print(f"  提取结果: {extracted}")

    # ② 规则引擎匹配
    hr = extracted.get("hardness_range")
    hardness_range = None
    if hr and isinstance(hr, list) and len(hr) == 2:
        hardness_range = tuple(hr)

    obs = Observation(                             # 构造观测对象
        hardness=extracted.get("hardness"),
        hardness_range=hardness_range,
        streak=extracted.get("streak"),
        luster=extracted.get("luster"),
        cleavage=extracted.get("cleavage"),
        fracture=extracted.get("fracture"),
        specific_gravity=extracted.get("specific_gravity"),
        crystal_system=extracted.get("crystal_system"),
        crystal_habit=extracted.get("crystal_habit"),
        color=extracted.get("color"),
        transparency=extracted.get("transparency"),
    )

    f = PhysicalFilter()                           # 规则引擎实例
    results = f.match(obs, top_k=top_k)            # 匹配结果列表

    # ③ LLM 解读
    print("  (LLM 正在解读结果...)")
    interpretation = interpret_results(description, results, extracted)  # LLM 白话解读

    return results, extracted, interpretation
