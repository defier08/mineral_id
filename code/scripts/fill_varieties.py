"""把 varieties 集合补成可独立成卡的完整文档。

原始数据只有 name_en，没有中文名、物性和母体关系，导致 14 个变种、
2823 张图片在图鉴里完全没有入口。

变种在矿物学上是母体的颜色/形态变体，物性（硬度、晶系、条带、解理）与母体一致，
所以这里先继承母体字段，再覆盖中文名、典型颜色和描述。
三个在库内没有对应母体的（普通角闪石、拉长石、奥长石）自带完整物性。

脚本可重复执行：按 name_en upsert，不会产生重复文档。
"""

import asyncio

from infra.mongo import get_async_collection

# 变种定义：name_en -> (中文名, 母体英文名, 典型颜色, 中文描述)
# 母体为 None 时表示该条目自带物性，见 SELF_CONTAINED。
VARIETIES: dict[str, tuple[str, str | None, list[str], str]] = {
    "agate": ("玛瑙", "quartz", ["white", "gray", "brown", "red"],
              "玉髓的条带状变种，由不同颜色的二氧化硅层交替沉积而成。"),
    "amazonite": ("天河石", "microcline", ["green", "blue-green"],
                  "微斜长石的绿色变种，颜色来自铅的微量替代，常与白色条纹共生。"),
    "amethyst": ("紫水晶", "quartz", ["purple"],
                 "石英的紫色透明变种，颜色源于铁杂质与辐照，加热后褪为黄色。"),
    "baikalit": ("贝加尔石", "diopside", ["green"],
                 "透辉石的深绿色变种，因产地贝加尔湖附近而得名。"),
    "carnelian": ("红玉髓", "quartz", ["orange-red", "red"],
                  "玉髓的橙红色变种，颜色来自铁的氧化物。"),
    "chalcedony": ("玉髓", "quartz", ["white", "gray", "blue"],
                   "石英的隐晶质变种，纤维状微晶集合体，蜡状至玻璃光泽。"),
    "chrysoprase": ("绿玉髓", "quartz", ["green"],
                    "玉髓的苹果绿色变种，颜色来自镍。"),
    "flint": ("燧石", "quartz", ["gray", "black"],
              "石英的隐晶质变种，坚硬、贝壳状断口，常见于沉积岩结核。"),
    "heliotrope": ("血滴石", "quartz", ["green", "red"],
                   "绿玉髓含红色氧化铁斑点的变种，俗称鸡血石。"),
    "jasper": ("碧玉", "quartz", ["red", "brown", "yellow"],
               "石英的隐晶质变种，因含杂质而呈不透明的不均一颜色。"),
    "smoky quartz": ("烟晶", "quartz", ["smoky brown", "gray"],
                     "石英的烟褐色透明变种，颜色由天然辐照产生的色心造成。"),
    "hornblende": ("普通角闪石", None, ["black", "dark green"],
                   "角闪石族最常见的成员，深色，两组解理交角约 56°，是与辉石的关键区别。"),
    "labrador": ("拉长石", None, ["gray", "play-of-color"],
                 "斜长石系列 An50–70 的成员，常见蓝绿色晕彩（拉长石晕彩效应）。"),
    "oligoclase": ("奥长石", None, ["white", "gray", "pale green"],
                   "斜长石系列 An10–30 的成员，多为白色至灰白色半透明晶体。"),
}

# 库内没有母体的条目，物性按矿物学标准值自填
SELF_CONTAINED: dict[str, dict] = {
    "hornblende": {
        "formula": "Ca₂(Mg,Fe,Al)₅(Al,Si)₈O₂₂(OH)₂",
        "mineral_class": "inosilicate (amphibole)",
        "subclass": "角闪石族",
        "crystal_system": "monoclinic",
        "hardness_min": 5.0,
        "hardness_max": 6.0,
        "streak": "white",
        "luster": "vitreous",
        "cleavage": "two directions at 56°/124°",
        "fracture": "uneven",
        "specific_gravity_min": 3.0,
        "specific_gravity_max": 3.4,
        "key_identifiers": ["两组解理交角约56°", "深色", "小刀可勉强刻动"],
    },
    "labrador": {
        "formula": "(Ca,Na)(Al,Si)₄O₈",
        "mineral_class": "tectosilicate (plagioclase)",
        "subclass": "斜长石系列",
        "crystal_system": "triclinic",
        "hardness_min": 6.0,
        "hardness_max": 6.5,
        "streak": "white",
        "luster": "vitreous",
        "cleavage": "perfect {001}, good {010}",
        "fracture": "conchoidal",
        "specific_gravity_min": 2.68,
        "specific_gravity_max": 2.72,
        "key_identifiers": ["蓝绿晕彩", "三斜晶系", "两组解理"],
    },
    "oligoclase": {
        "formula": "(Na,Ca)(Al,Si)₄O₈",
        "mineral_class": "tectosilicate (plagioclase)",
        "subclass": "斜长石系列",
        "crystal_system": "triclinic",
        "hardness_min": 6.0,
        "hardness_max": 6.5,
        "streak": "white",
        "luster": "vitreous",
        "cleavage": "perfect {001}, good {010}",
        "fracture": "conchoidal",
        "specific_gravity_min": 2.62,
        "specific_gravity_max": 2.66,
        "key_identifiers": ["白色至灰白", "三斜晶系", "聚片双晶"],
    },
}

# 从母体继承的字段：物性完全一致，不重复维护
INHERIT = (
    "mineral_class", "subclass", "formula", "crystal_system",
    "hardness_min", "hardness_max", "hardness_reliability",
    "luster", "streak", "cleavage", "fracture",
    "specific_gravity_min", "specific_gravity_max",
    "transparency", "occurrence", "typical_paragenesis",
    "key_identifiers", "rarity", "source",
)


async def main() -> None:
    minerals = get_async_collection("minerals")
    varieties = get_async_collection("varieties")

    parents = {
        doc["name_en"]: doc
        async for doc in minerals.find({})
    }

    for name_en, (name_zh, parent_en, colors, description) in VARIETIES.items():
        doc: dict = {
            "name_en": name_en,
            "name_zh": name_zh,
            "aliases": [],
            "is_variety": True,
            "variety_of": parent_en,
            "color_typical": colors,
            "color_varieties": [],
            "description_zh": description,
            "has_images": True,
        }

        if parent_en is None:
            doc.update(SELF_CONTAINED[name_en])
        else:
            parent = parents.get(parent_en)
            if parent is None:
                raise SystemExit(f"母体不存在: {parent_en} (变种 {name_en})")
            for field in INHERIT:
                if field in parent:
                    doc[field] = parent[field]
            doc["source"] = parent.get("source", "")

        # 图片数按实际集合统计，不用母体的 image_count
        doc["image_count"] = await get_async_collection("mineral_images").count_documents(
            {"name_en": name_en}
        )

        await varieties.replace_one({"name_en": name_en}, doc, upsert=True)
        print(f"  {name_zh:8} ({name_en:14}) 母体={parent_en or '自带':10} 图片={doc['image_count']}")

    # proustite 的中文名此前误用了 pyrargyrite 的别名「浓红银矿」，
    # 标准名是「淡红银矿」，旧名保留进 aliases 便于检索
    result = await minerals.update_one(
        {"name_en": "proustite"},
        {"$set": {"name_zh": "淡红银矿",
                  "aliases": ["浓红银矿", "硫砷银矿"]}},
    )
    print(f"\nproustite 中文名修正: matched={result.matched_count} modified={result.modified_count}")

    total = await varieties.count_documents({})
    print(f"varieties 现有 {total} 条")


asyncio.run(main())