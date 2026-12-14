"""晶系与矿物大类的双语对照表。

数据库里同一含义存在中英文两种写法（`monoclinic` 与 `单斜晶系` 各 9/5 条），
精确筛选会把它们当成两个值，选一个就漏掉另一半。这里统一成"内部用英文、
显示用中文"，筛选时把两种写法一起展开成 `$in`，既不动数据也不漏结果。
"""

# 晶系：标准英文名 -> 中文名
CRYSTAL_SYSTEMS: dict[str, str] = {
    "isometric": "等轴晶系",
    "tetragonal": "四方晶系",
    "hexagonal": "六方晶系",
    "trigonal": "三方晶系",
    "orthorhombic": "斜方晶系",
    "monoclinic": "单斜晶系",
    "triclinic": "三斜晶系",
    "amorphous": "非晶质",
}

# 矿物大类：标准英文名 -> 中文名
MINERAL_CLASSES: dict[str, str] = {
    "native element": "自然元素",
    "sulfide": "硫化物",
    "sulfosalt": "硫盐",
    "oxide": "氧化物",
    "oxide (spinel)": "氧化物（尖晶石族）",
    "silicate": "硅酸盐",
    "nesosilicate": "岛状硅酸盐",
    "nesosilicate (garnet)": "岛状硅酸盐（石榴子石族）",
    "inosilicate": "链状硅酸盐",
    "inosilicate (pyroxene)": "链状硅酸盐（辉石族）",
    "inosilicate (pyroxenoid)": "链状硅酸盐（似辉石族）",
    "inosilicate (amphibole)": "链状硅酸盐（角闪石族）",
    "cyclosilicate": "环状硅酸盐",
    "phyllosilicate": "层状硅酸盐",
    "phyllosilicate (mica)": "层状硅酸盐（云母族）",
    "tectosilicate": "架状硅酸盐",
    "tectosilicate (zeolite)": "架状硅酸盐（沸石族）",
    "tectosilicate (plagioclase)": "架状硅酸盐（斜长石）",
    "tectosilicate (k-feldspar)": "架状硅酸盐（钾长石）",
    "carbonate": "碳酸盐",
    "sulfate": "硫酸盐",
    "phosphate": "磷酸盐",
    "halide": "卤化物",
    "silica (amorphous)": "二氧化硅（非晶质）",
    "organic": "有机物",
}

# 中文名 -> 标准英文名，用于把前端传来的中文筛选值折回英文
_CRYSTAL_BY_LABEL = {label: key for key, label in CRYSTAL_SYSTEMS.items()}
_CLASS_BY_LABEL = {label: key for key, label in MINERAL_CLASSES.items()}


# 把库里的晶系值转成中文；查不到的原样返回，避免丢数据。
def label_crystal_system(value: str | None) -> str:
    key = str(value or "").strip()
    if not key:
        return ""
    if key in _CRYSTAL_BY_LABEL:
        return key
    return CRYSTAL_SYSTEMS.get(key.lower(), key)


# 把库里的矿物大类值转成中文；查不到的原样返回。
def label_mineral_class(value: str | None) -> str:
    key = str(value or "").strip()
    if not key:
        return ""
    if key in _CLASS_BY_LABEL:
        return key
    return MINERAL_CLASSES.get(key.lower(), key)


# 把前端传来的筛选值展开成库里可能存在的全部写法。
#
# 参数:
#     value: 中文标签或英文原名，前端下拉给的是中文。
# 返回:
#     形如 `["monoclinic", "单斜晶系"]` 的列表，供 MongoDB 用 $in 精确匹配；
#     空值返回空列表，调用方据此不做限制。
def crystal_system_variants(value: str | None) -> list[str]:
    key = str(value or "").strip()
    if not key:
        return []
    canonical = _CRYSTAL_BY_LABEL.get(key) or key.lower()
    variants = {key, canonical}
    label = CRYSTAL_SYSTEMS.get(canonical)
    if label:
        variants.add(label)
    return sorted(variants)


# 同 crystal_system_variants，用于矿物大类。
def mineral_class_variants(value: str | None) -> list[str]:
    key = str(value or "").strip()
    if not key:
        return []
    canonical = _CLASS_BY_LABEL.get(key) or key.lower()
    variants = {key, canonical}
    label = MINERAL_CLASSES.get(canonical)
    if label:
        variants.add(label)
    return sorted(variants)


# 把一组原始值转成中文后去重排序，供下拉框使用。
def unique_labels(values: list[str], kind: str) -> list[str]:
    if kind == "crystal_system":
        labels = {label_crystal_system(item) for item in values}
    else:
        labels = {label_mineral_class(item) for item in values}
    return sorted(item for item in labels if item)


# 光泽：库里同样是中英混存，还带 `a to b`、`a/b` 这类组合写法。
# 表要覆盖库中出现的全部取值，避免逐词拼装把「金属光泽至土状光泽」拼错。
LUSTERS: dict[str, str] = {
    "vitreous": "玻璃光泽",
    "metallic": "金属光泽",
    "adamantine": "金刚光泽",
    "resinous": "树脂光泽",
    "pearly": "珍珠光泽",
    "silky": "丝绢光泽",
    "greasy": "油脂光泽",
    "dull": "土状光泽",
    "earthy": "土状光泽",
    "submetallic": "半金属光泽",
    "adamantine to submetallic": "金刚光泽至半金属光泽",
    "metallic/dull": "金属光泽至土状光泽",
    "metallic to dull": "金属光泽至土状光泽",
    "resinous/adamantine": "树脂光泽至金刚光泽",
    "vitreous/pearly": "玻璃光泽至珍珠光泽",
    "metallic/adamantine": "金属光泽至金刚光泽",
    "玻璃光泽": "玻璃光泽",
    "金属光泽": "金属光泽",
    "金刚光泽": "金刚光泽",
    "玻璃光泽至珍珠光泽": "玻璃光泽至珍珠光泽",
    "玻璃光泽至丝绢光泽": "玻璃光泽至丝绢光泽",
    "玻璃光泽至土状光泽": "玻璃光泽至土状光泽",
}

# 条痕：本质是颜色描述，组合比光泽更零碎（棕灰、浅黄棕、铜红等），
# 同样按整值建表；条痕颜色本身有鉴定意义，不能意译。
STREAKS: dict[str, str] = {
    "white": "白色",
    "black": "黑色",
    "gray": "灰色",
    "grey": "灰色",
    "lead-gray": "铅灰色",
    "dark gray": "深灰色",
    "dark grey": "深灰色",
    "silver-white": "银白色",
    "gray-black": "灰黑色",
    "green-black": "绿黑色",
    "greenish-black": "绿黑色",
    "brownish-red": "棕红色",
    "purplish-red": "紫红色",
    "red-brown": "红棕色",
    "copper-red": "铜红色",
    "gold-yellow": "金黄色",
    "brown-gray": "棕灰色",
    "brownish-gray": "棕灰色",
    "gray-green": "灰绿色",
    "red": "红色",
    "dark brown": "深棕色",
    "light brown": "浅棕色",
    "pale green": "浅绿色",
    "pale yellow-brown": "浅黄棕色",
    "pale brown to white": "浅棕色至白色",
    "white-blue": "白蓝色",
    "白色": "白色",
    "淡绿色": "淡绿色",
    "灰黑色": "灰黑色",
    "灰绿色": "灰绿色",
}


# 按整值查表翻译；查不到时退回英文分词规则，避免新数据直接漏成英文。
#
# 参数:
#     value: 库里的原始取值，可能已经是中文。
#     table: 整值对照表，键为小写英文。
# 返回:
#     中文名；无法识别的部分保持原样，不丢信息。
def _label_value(value: str | None, table: dict[str, str]) -> str:
    key = str(value or "").strip()
    if not key:
        return ""
    if key in table:
        return table[key]
    lowered = key.lower()
    if lowered in table:
        return table[lowered]

    # 未收录：把 `a to b` / `a/b` 拆开，逐段查单词表再拼回
    for sep, joiner in ((" to ", "至"), ("/", "、"), ("–", "至")):
        if sep in key:
            parts = [_label_value(part, table) for part in key.split(sep)]
            return joiner.join(item for item in parts if item)
    return key


# 把库里的光泽值转成中文。
def label_luster(value: str | None) -> str:
    return _label_value(value, LUSTERS)


# 把库里的条痕值转成中文。
def label_streak(value: str | None) -> str:
    return _label_value(value, STREAKS)


# 亚类与族名：subclass 字段历史上混装了三种东西——与大类重复的分类名、
# 矿物种属（`argentite group`）、以及中文亚类（`碱式碳酸盐`）。
# 数据已按「与大类重复就置空、其余统一中文」清洗过，这里只做兜底翻译，
# 避免新导入的数据又把英文漏到页面上。
SUBCLASSES: dict[str, str] = {
    "cassiterite group": "锡石族",
    "corundum group": "刚玉族",
    "spinel group": "尖晶石族",
    "argentite group": "辉银矿族",
    "native metal": "自然金属",
    "native nonmetal": "自然非金属",
    "phyllosilicate": "层状硅酸盐",
    "sorosilicate": "群状硅酸盐",
}


# 把亚类转成中文，并抹掉与大类重复的部分。
#
# 参数:
#     value: 库里的 subclass 原始值，可能为空、英文族名或中文亚类。
#     mineral_class: 同一条目的矿物大类，用来判断是否重复。
# 返回:
#     中文亚类；为空或与本条大类显示名相同时返回空串，
#     前端据此不渲染「硅酸盐 · 硅酸盐」这种重复。
def label_subclass(value: str | None, mineral_class: str | None = None) -> str:
    key = str(value or "").strip()
    if not key:
        return ""
    # 亚类与大类共用词表（`inosilicate (pyroxene)` 这类带族名括注的值也在其中）
    label = MINERAL_CLASSES.get(key.lower()) or SUBCLASSES.get(key.lower()) or key
    if mineral_class and label == label_mineral_class(mineral_class):
        return ""
    return label


# 矿物颜色：color_typical 中英混存，且大量是复合词（`lead-gray`、
# `pale brass-yellow`）与金属锖色（`green tarnish`）。
# 键统一小写，值 = (中文名, 色点用的十六进制)。
COLORS: dict[str, tuple[str, str]] = {
    "colorless": ("无色", "#EFEDE6"),
    "无色透明": ("无色", "#EFEDE6"),
    "white": ("白色", "#F7F5EF"),
    "白色": ("白色", "#F7F5EF"),
    "灰白色": ("灰白色", "#E3DFD6"),
    "silver-white": ("银白色", "#E8E8E8"),
    "tin-white": ("锡白色", "#EDEDEA"),
    "black": ("黑色", "#1B1B1B"),
    "黑色": ("黑色", "#1B1B1B"),
    "iron-black": ("铁黑色", "#211F1D"),
    "brown-black": ("棕黑色", "#2B211B"),
    "gray": ("灰色", "#9A968A"),
    "grey": ("灰色", "#9A968A"),
    "浅灰色": ("浅灰色", "#BEBBB2"),
    "silver-gray": ("银灰色", "#B9BDC0"),
    "steel-gray": ("钢灰色", "#6E7378"),
    "lead-gray": ("铅灰色", "#5C6166"),
    "yellow": ("黄色", "#E3C343"),
    "pale yellow": ("浅黄色", "#F0E1A0"),
    "brass-yellow": ("黄铜色", "#C9A227"),
    "pale brass-yellow": ("浅黄铜色", "#DCC06A"),
    "bronze-yellow": ("青铜黄色", "#A87C36"),
    "gold-yellow": ("金黄色", "#D4AF37"),
    "orange": ("橙色", "#E08A2E"),
    "red": ("红色", "#B03A2E"),
    "deep red": ("深红色", "#7E1F1A"),
    "scarlet-red": ("猩红色", "#C62828"),
    "vermilion": ("朱红色", "#D33A2C"),
    "flesh-red": ("肉红色", "#D98878"),
    "copper-red": ("铜红色", "#B25A3E"),
    "新鲜面铜红色": ("新鲜面铜红色", "#C06A48"),
    "earth-red": ("土红色", "#A0522D"),
    "red-brown": ("红棕色", "#8B4A2F"),
    "brownish-red": ("棕红色", "#9E4B34"),
    "brown": ("棕色", "#7B5233"),
    "yellow-brown": ("黄棕色", "#A0813F"),
    "smoky brown": ("烟棕色", "#6B5B4B"),
    "green": ("绿色", "#3D8B4A"),
    "dark green": ("深绿色", "#1F5C34"),
    "light green": ("浅绿色", "#8CC08A"),
    "pale green": ("浅绿色", "#A8CFA0"),
    "淡绿色": ("淡绿色", "#B8D9AE"),
    "鲜绿色": ("鲜绿色", "#2FA84F"),
    "蓝绿色": ("蓝绿色", "#2E8B87"),
    "green tarnish": ("绿色锖色", "#5C8A5A"),
    "blue": ("蓝色", "#2E5EAA"),
    "pale blue": ("浅蓝色", "#9BB8DE"),
    "purple": ("紫色", "#7D5BA6"),
    "pink": ("粉色", "#D98BA5"),
    "silver-pink": ("银粉色", "#D8A7A7"),
    "绿松石色": ("绿松石色", "#40B5AD"),
    "gray tarnish": ("灰色锖色", "#7A7F83"),
    "red tarnish": ("红色锖色", "#9C5B4A"),
    "brown tarnish": ("棕色锖色", "#7A6151"),
    "tarnish": ("锖色", "#6F7A73"),
    "play-of-color": ("晕彩", "#7FC7C9"),
}

# 未收录颜色的回落色：中性灰，和卡片底色能区分开
FALLBACK_COLOR_HEX = "#9A968A"


# 把库里的颜色值转成中文；查不到的原样返回。
def label_color(value: str | None) -> str:
    key = str(value or "").strip()
    if not key:
        return ""
    entry = COLORS.get(key) or COLORS.get(key.lower())
    return entry[0] if entry else key


# 取颜色对应的十六进制色值，供卡片色点渲染。
#
# 参数:
#     value: 原始颜色值（英文或中文）。
# 返回:
#     形如 `#B03A2E` 的色值；未收录时回落到中性灰，不让色点消失。
def color_hex(value: str | None) -> str:
    key = str(value or "").strip()
    if not key:
        return FALLBACK_COLOR_HEX
    entry = COLORS.get(key) or COLORS.get(key.lower())
    return entry[1] if entry else FALLBACK_COLOR_HEX


# 把一组颜色值转成中文列表，顺序保持不变（与 color_swatches 一一对应）。
def label_colors(values: list[str] | None) -> list[str]:
    return [label_color(item) for item in (values or []) if str(item or "").strip()]


# 把一组颜色值转成十六进制列表，顺序与 label_colors 一致。
def color_hexes(values: list[str] | None) -> list[str]:
    return [color_hex(item) for item in (values or []) if str(item or "").strip()]


# 晶习：库内英文为主、少量中文，术语固定，按整值建表。
HABITS: dict[str, str] = {
    "massive": "块状",
    "prismatic": "柱状",
    "hexagonal prismatic": "六方柱状",
    "pyramidal": "锥状",
    "granular": "粒状",
    "dendritic": "树枝状",
    "octahedral": "八面体",
    "dodecahedral": "十二面体",
    "tabular": "板状",
    "bladed": "刀片状",
    "micaceous": "云母状",
    "foliated": "片状",
    "fibrous": "纤维状",
    "asbestiform": "石棉状",
    "wiry": "发丝状",
    "wire": "丝状",
    "filiform": "线状",
    "reniform": "肾状",
    "botryoidal": "葡萄状",
    "oolitic": "鲕状",
    "earthy": "土状",
    "earthly": "土状",
    "stalactitic": "钟乳状",
    "colloform": "胶体状",
}

# 断口：同样整值建表，组合写法用 `/` 分隔。
FRACTURES: dict[str, str] = {
    "uneven": "参差状",
    "subconchoidal": "亚贝壳状",
    "conchoidal": "贝壳状",
    "splintery": "片状",
    "hackly": "锯齿状",
    "earthy": "土状",
    "sectile": "可切性",
    "flexible in thin sheets": "薄片可弯曲",
    "conchoidal/uneven": "贝壳状、参差状",
    "uneven/subconchoidal": "参差状、亚贝壳状",
}

# 解理：带米勒指数与交角，必须整值翻译，逐词拼会把 {001} 与交角读错。
CLEAVAGES: dict[str, str] = {
    "none": "无",
    "poor": "差",
    "indistinct": "不明显",
    "perfect basal": "底面完全解理",
    "perfect basal {001}": "底面 {001} 完全解理",
    "perfect basal {010}": "底面 {010} 完全解理",
    "perfect basal/parrallel": "底面完全解理（平行）",
    "imperfect basal": "底面不完全解理",
    "imperfect prismatic": "柱面不完全解理",
    "perfect prismatic": "柱面完全解理",
    "poor prismatic": "柱面差解理",
    "prismatic": "柱面解理",
    "prismatic {110}": "柱面 {110}",
    "prismatic {110} 56/124°": "柱面 {110}，交角 56°/124°",
    "prismatic {110} 87/93°": "柱面 {110}，交角 87°/93°",
    "prismatic {110} at 56°/124°": "柱面 {110}，交角 56°/124°",
    "perfect {001}": "{001} 完全解理",
    "perfect {010}": "{010} 完全解理",
    "perfect {100}": "{100} 完全解理",
    "perfect {101}": "{101} 完全解理",
    "perfect {110}": "{110} 完全解理",
    "perfect {100}/{001}": "{100}/{001} 完全解理",
    "perfect {001}/{010} ~90°": "{001}/{010} 完全解理，约 90°",
    "perfect {001}/{010} ~86°": "{001}/{010} 完全解理，约 86°",
    "good {010}": "{010} 良好解理",
    "perfect rhombohedral": "菱面体完全解理",
    "perfect rhombohedral {1011}": "菱面体 {1011} 完全解理",
    "perfect octahedral {111}": "八面体 {111} 完全解理",
    "perfect dodecahedral {110}": "十二面体 {110} 完全解理",
    "perfect cubic": "立方体完全解理",
    "perfect cubic {100}": "立方体 {100} 完全解理",
    "none (conchoidal fracture)": "无（贝壳状断口）",
    "none (octahedral parting)": "无（八面体裂理）",
    "conchoidal": "贝壳状",
    "uneven": "参差状",
}


# 晶习、断口、解理共用的整值查表；中文值原样返回。
def _label_term(value: str | None, table: dict[str, str]) -> str:
    key = str(value or "").strip()
    if not key:
        return ""
    return table.get(key) or table.get(key.lower()) or key


# 把晶习列表转成中文，保持原顺序。
def label_habits(values: list[str] | None) -> list[str]:
    result = []
    for item in values or []:
        label = _label_term(item, HABITS)
        if label:
            result.append(label)
    return result


# 把断口值转成中文。
def label_fracture(value: str | None) -> str:
    return _label_term(value, FRACTURES)


# 把解理值转成中文。
def label_cleavage(value: str | None) -> str:
    return _label_term(value, CLEAVAGES)