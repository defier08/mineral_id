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