"""自由描述 → 结构化物理性质（纯本地规则，零模型推理）。

问答首屏要在几百毫秒内给出候选矿物，所以这里不用 LLM 抽取，而是用有序
词表和少量正则做确定性匹配。抽取结果的键与 Observation 字段一一对应，
可以直接交给规则引擎打分。

覆盖范围刻意收窄：只认常见中文俗称、英文术语和显式数字，不做语义推断。
没认出来的字段留空，由规则引擎跳过，避免把猜测当成观测值。
"""

import re

# 俗称 → 硬度近似值。长词在前，避免「小刀能划动」被「刀能划动」提前截断
HARDNESS_HINTS = (
    ("指甲能划动", 2.5), ("指甲可划动", 2.5), ("指甲划得动", 2.5),
    ("铜币能划动", 3.5), ("铜币可划动", 3.5),
    ("小刀能划动", 5.5), ("小刀可划动", 5.5), ("小刀划得动", 5.5),
    ("刀能划动", 5.5), ("刀划得动", 5.5), ("刀划不动", 6.0),
    ("划不动玻璃", 7.0), ("能划动玻璃", 7.0), ("划得动玻璃", 7.0),
)

LUSTER_TERMS = (
    ("玻璃光泽", "vitreous"), ("金属光泽", "metallic"), ("珍珠光泽", "pearly"),
    ("油脂光泽", "greasy"), ("土状光泽", "dull"), ("树脂光泽", "resinous"),
    ("金刚光泽", "adamantine"), ("丝绢光泽", "silky"), ("蜡状光泽", "waxy"),
    ("vitreous", "vitreous"), ("metallic", "metallic"), ("pearly", "pearly"),
    ("greasy", "greasy"), ("dull", "dull"), ("resinous", "resinous"),
)

STREAK_TERMS = (
    ("条痕白色", "white"), ("白色条痕", "white"), ("白条痕", "white"), ("条痕白", "white"),
    ("条痕灰色", "gray"), ("灰色条痕", "gray"), ("灰条痕", "gray"),
    ("条痕黑色", "black"), ("黑色条痕", "black"), ("黑条痕", "black"),
    ("条痕绿色", "green"), ("绿黑色条痕", "greenish black"),
    ("条痕红褐色", "reddish"), ("条痕褐色", "brown"), ("条痕黄色", "yellow"),
    ("white streak", "white"), ("black streak", "black"),
)

COLOR_TERMS = (
    ("无色", "colorless"), ("白色", "white"), ("灰色", "gray"), ("黑色", "black"),
    ("红色", "red"), ("粉色", "pink"), ("棕色", "brown"), ("褐色", "brown"),
    ("黄色", "yellow"), ("橙色", "orange"), ("绿色", "green"), ("蓝色", "blue"),
    ("紫色", "purple"), ("暗绿色", "green"), ("金黄色", "yellow"), ("深灰色", "gray"),
    ("colorless", "colorless"), ("white", "white"), ("gray", "gray"),
    ("black", "black"), ("red", "red"), ("pink", "pink"), ("brown", "brown"),
    ("yellow", "yellow"), ("orange", "orange"), ("green", "green"),
    ("blue", "blue"), ("purple", "purple"),
)

HABIT_TERMS = (
    ("长柱状", "prismatic"), ("短柱状", "prismatic"), ("柱状", "prismatic"),
    ("板状", "tabular"), ("片状", "tabular"), ("针状", "acicular"),
    ("纤维状", "fibrous"), ("葡萄状", "botryoidal"), ("肾状", "botryoidal"),
    ("粒状", "granular"), ("块状", "massive"), ("土状", "earthy"),
    ("prismatic", "prismatic"), ("tabular", "tabular"), ("massive", "massive"),
    ("granular", "granular"), ("fibrous", "fibrous"),
)

SYSTEM_TERMS = (
    ("等轴晶系", "isometric"), ("六方晶系", "hexagonal"), ("三方晶系", "trigonal"),
    ("四方晶系", "tetragonal"), ("斜方晶系", "orthorhombic"),
    ("单斜晶系", "monoclinic"), ("三斜晶系", "triclinic"),
    ("等轴", "isometric"), ("六方", "hexagonal"), ("三方", "trigonal"),
    ("四方", "tetragonal"), ("斜方", "orthorhombic"), ("单斜", "monoclinic"),
    ("isometric", "isometric"), ("hexagonal", "hexagonal"),
    ("trigonal", "trigonal"), ("tetragonal", "tetragonal"),
    ("orthorhombic", "orthorhombic"), ("monoclinic", "monoclinic"),
)

HARDNESS_RANGE_RE = re.compile(
    r"硬度\s*(?:约|大约|为|是|在)?\s*(\d+(?:\.\d+)?)\s*(?:到|至|~|-)\s*(\d+(?:\.\d+)?)"
)
HARDNESS_RE = re.compile(r"硬度\s*(?:约|大约|为|是|在|是)?\s*(\d+(?:\.\d+)?)")
GRAVITY_RE = re.compile(r"比重\s*(?:约|大约|为|是)?\s*(\d+(?:\.\d+)?)")


def _first(text: str, terms: tuple[tuple[str, object], ...]):
    """取词表里第一个命中的值。

    参数:
        text: 已转小写的提问文本。
        terms: (触发词, 归一值) 的有序列表。
    返回:
        命中的值；一个都没命中时返回 None。
    """
    for word, value in terms:
        if word in text:
            return value
    return None


def _all(text: str, terms: tuple[tuple[str, str], ...]) -> list[str]:
    """取词表里所有命中的值，按词表顺序去重。

    参数:
        text: 已转小写的提问文本。
        terms: (触发词, 归一值) 的有序列表。
    返回:
        命中的值列表，可能为空。
    """
    found: list[str] = []
    for word, value in terms:
        if word in text and value not in found:
            found.append(value)
    return found


def extract_properties(description: str) -> dict:
    """把自由描述抽成 Observation 字段名 → 值 的字典。

    参数:
        description: 用户提问或矿物外观描述，中英文均可。
    返回:
        只包含成功抽到的键，未提及的字段不出现。显式数字与区间优先于
        俗称推断（例如「硬度 7」不会被「能划动玻璃」覆盖）。
    """
    text = description.strip().lower()
    if not text:
        return {}

    extracted: dict = {}

    matched_range = HARDNESS_RANGE_RE.search(text)
    if matched_range:
        extracted["hardness_range"] = (float(matched_range.group(1)), float(matched_range.group(2)))
    else:
        matched_number = HARDNESS_RE.search(text)
        if matched_number:
            extracted["hardness"] = float(matched_number.group(1))
        else:
            hint = _first(text, HARDNESS_HINTS)
            if hint is not None:
                extracted["hardness"] = hint

    matched_gravity = GRAVITY_RE.search(text)
    if matched_gravity:
        extracted["specific_gravity"] = float(matched_gravity.group(1))

    for name, terms in (
        ("streak", STREAK_TERMS),
        ("luster", LUSTER_TERMS),
        ("crystal_system", SYSTEM_TERMS),
    ):
        value = _first(text, terms)
        if value is not None:
            extracted[name] = value

    # 条痕短语常含颜色词（「条痕白色」），抽颜色前先删掉该短语，
    # 否则条痕色会被误当成矿物颜色多算一个维度
    color_text = text
    for word, _ in STREAK_TERMS:
        if word in color_text:
            color_text = color_text.replace(word, "", 1)
            break

    colors = _all(color_text, COLOR_TERMS)
    if colors:
        extracted["color"] = colors

    habits = _all(text, HABIT_TERMS)
    if habits:
        extracted["crystal_habit"] = habits

    return extracted
