"""清洗 subclass 语义，并修掉两处不干净的化学式。

subclass 历史上混装了三类内容：
  1. 与大类完全重复的分类名（carbonate | carbonate）——纯冗余；
  2. 英文矿物种属（argentite group、native metal）；
  3. 中文亚类（碱式碳酸盐、铜硫化物）。

清洗规则：
  - 转中文后与大类显示名相同 → 删除该字段，详情页不再出现「硅酸盐 · 硅酸盐」；
  - 其余一律落成中文，保留族/亚类信息；
  - varieties 集合复制过母体字段，同步清洗一遍。

化学式：
  - eudialyte 原来截断成 `Na₁₅Ca₆Fe₃Zr₃SiO₁₉...`，补全为真实组成；
  - amber 的 `C₁₀H₁₆O (fossil resin)` 去掉英文注释。

脚本可重复执行，已清洗过的字段不会再次变化。
"""

import asyncio

from engine.mineral_labels import label_mineral_class, label_subclass
from infra.mongo import get_async_collection

# 需要修正的化学式
FORMULA_FIXES: dict[str, str] = {
    "eudialyte": "Na₁₅Ca₆Fe₃Zr₃Si₂₅O₇₃(OH)₃",
    "amber": "C₁₀H₁₆O",
}

# 结构类亚类提升进大类：这 8 条把结构信息写在 subclass 里，
# 而其余同类条目都把结构写进大类（`链状硅酸盐（辉石族）`）。
# 提升后分类粒度统一，否则「硅酸盐」筛选项下只剩这几条。
PROMOTE_CLASS: dict[str, str] = {
    "quartz": "tectosilicate",
    "topaz": "nesosilicate",
    "actinolite": "inosilicate (amphibole)",
    "beryl": "cyclosilicate",
    "muscovite": "phyllosilicate (mica)",
    "chrysocolla": "phyllosilicate",
    "augite": "inosilicate (pyroxene)",
    "spodumene": "inosilicate (pyroxene)",
}

# 成分细分（铜硫化物、碱式碳酸盐）本来就该留在 subclass，
# 这几条只需要把大类从中文换成与其余条目一致的英文规范值。
NORMALIZE_CLASS: dict[str, str] = {
    "bornite": "sulfide",
    "malachite": "carbonate",
}


async def clean_collection(name: str) -> tuple[int, int]:
    coll = get_async_collection(name)
    dropped = 0
    relabeled = 0
    async for doc in coll.find({}, {"_id": 1, "name_en": 1, "mineral_class": 1, "subclass": 1}):
        raw = doc.get("subclass")
        if not raw:
            continue
        cleaned = label_subclass(raw, doc.get("mineral_class"))
        if not cleaned:
            await coll.update_one({"_id": doc["_id"]}, {"$unset": {"subclass": ""}})
            dropped += 1
            print(f"  [删除] {name:9} {doc.get('name_en'):16} {raw!r} 与大类 "
                  f"{label_mineral_class(doc.get('mineral_class'))!r} 重复")
        elif cleaned != raw:
            await coll.update_one({"_id": doc["_id"]}, {"$set": {"subclass": cleaned}})
            relabeled += 1
            print(f"  [转中文] {name:9} {doc.get('name_en'):16} {raw!r} -> {cleaned!r}")
    return dropped, relabeled


# 把结构类亚类提升进大类，变种跟着母体走。
#
# 参数:
#     无。
# 返回:
#     实际改动条数（矿物 + 变种）。
async def promote_silicate_class() -> int:
    minerals = get_async_collection("minerals")
    varieties = get_async_collection("varieties")
    changed = 0

    for name_en, new_class in PROMOTE_CLASS.items():
        result = await minerals.update_one(
            {"name_en": name_en},
            {"$set": {"mineral_class": new_class},
             "$unset": {"subclass": ""}},
        )
        if result.modified_count:
            changed += 1
            print(f"  [提升] minerals  {name_en:16} -> {new_class}")

        # 变种复制过母体字段，母体升级后要一起改
        var_result = await varieties.update_many(
            {"variety_of": name_en},
            {"$set": {"mineral_class": new_class},
             "$unset": {"subclass": ""}},
        )
        if var_result.modified_count:
            changed += var_result.modified_count
            print(f"  [提升] varieties {name_en:16} 变种 {var_result.modified_count} 条同步")

    for name_en, new_class in NORMALIZE_CLASS.items():
        result = await minerals.update_one(
            {"name_en": name_en},
            {"$set": {"mineral_class": new_class}},
        )
        if result.modified_count:
            changed += 1
            print(f"  [规范] minerals  {name_en:16} 大类 -> {new_class}（亚类保留）")

    return changed


async def main() -> None:
    print("== 清洗 subclass ==")
    total_dropped = 0
    total_relabeled = 0
    for name in ("minerals", "varieties"):
        dropped, relabeled = await clean_collection(name)
        total_dropped += dropped
        total_relabeled += relabeled
    print(f"合计：删除冗余 {total_dropped} 条，转中文 {total_relabeled} 条\n")

    print("== 提升只写 silicate 的大类 ==")
    promoted = await promote_silicate_class()
    print(f"合计：改动 {promoted} 条\n")

    print("== 修正化学式 ==")
    minerals = get_async_collection("minerals")
    for name_en, formula in FORMULA_FIXES.items():
        doc = await minerals.find_one({"name_en": name_en}, {"_id": 1, "formula": 1})
        if not doc:
            print(f"  {name_en}: 不存在，跳过")
            continue
        if doc.get("formula") == formula:
            print(f"  {name_en}: 已是 {formula}，跳过")
            continue
        await minerals.update_one({"_id": doc["_id"]}, {"$set": {"formula": formula}})
        print(f"  {name_en}: {doc.get('formula')!r} -> {formula!r}")

    # 复核：清洗后不应再有英文族名漏网
    left = []
    async for doc in minerals.find({}, {"_id": 0, "name_en": 1, "subclass": 1}):
        value = str(doc.get("subclass") or "")
        if value and any(ch.isascii() and ch.isalpha() for ch in value):
            left.append((doc.get("name_en"), value))
    print(f"\n仍含英文的 subclass: {left or '无'}")


asyncio.run(main())