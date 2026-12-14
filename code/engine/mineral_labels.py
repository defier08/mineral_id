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