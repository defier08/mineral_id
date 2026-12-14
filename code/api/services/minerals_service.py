"""矿物图鉴服务 — 异步读取 MongoDB"""

import re
from typing import Optional, get_origin

from infra.mongo import get_async_collection

from engine.mineral_labels import (
    color_hexes, crystal_system_variants, label_cleavage, label_colors,
    label_crystal_system, label_fracture, label_habits, label_luster,
    label_mineral_class, label_streak, label_subclass,
    mineral_class_variants, unique_labels,
)

from api.schemas import MineralImagesResponse, MineralListResponse, MineralOut

MAX_SAMPLE_IMAGES = 3  # 每矿物返回给前端的示例图数量
IMAGE_PAGE_SIZE = 48  # 详情页每次加载的图片数量，避免一次渲染上千张


# 按响应模型字段生成投影，新增字段时无需两处维护；显式排除 _id
PROJECTION = {field: 1 for field in MineralOut.model_fields.keys()}
PROJECTION["_id"] = 0

# 补齐文档缺失字段，保证能直接构造 MineralOut。
#
# 参数:
#     doc: MongoDB 返回的原始文档，历史桩数据可能缺字段或值为 null。
# 返回:
#     字段名 → 值的新字典：字符串补空串、整数补 0、列表补空列表，
#     Optional 字段保持 None；中文名缺失时退回英文名显示。
# 列表字段用 get_origin 判断，不能用 `is list[str]`：
# 每次求值都会生成新的 GenericAlias 对象，identity 比较永远为 False。
def _normalize(doc: dict) -> dict:
    out = {}
    for k, field in MineralOut.model_fields.items():
        v = doc.get(k)
        if v is None:
            if k == "name_zh":
                v = doc.get("name_en") or ""
            elif field.annotation is str:
                v = ""
            elif field.annotation is int:
                v = 0
            elif field.annotation is bool:
                v = False
            elif get_origin(field.annotation) is list:
                v = []
            # 其余 Optional 字段保持 None
        out[k] = v

    # 库内中英文写法混存，出口统一成中文，前端与下拉框才对得上
    out["crystal_system"] = label_crystal_system(out.get("crystal_system"))
    out["mineral_class"] = label_mineral_class(out.get("mineral_class"))
    out["streak"] = label_streak(out.get("streak"))
    out["luster"] = label_luster(out.get("luster"))
    # 晶习、解理、断口同样是英文原文，一并转中文，详情页不再中英混排
    out["crystal_habit"] = label_habits(out.get("crystal_habit"))
    out["cleavage"] = label_cleavage(out.get("cleavage"))
    out["fracture"] = label_fracture(out.get("fracture"))
    # 亚类与大类重复时置空，避免详情页出现「硅酸盐 · 硅酸盐」
    out["subclass"] = label_subclass(out.get("subclass"), out.get("mineral_class")) or None
    # 颜色：中文名给人看，十六进制色值给色点用，两者顺序必须一致，
    # 所以先按原始值算 swatches，再整体替换成中文
    out["color_swatches"] = color_hexes(out.get("color_typical"))
    out["color_typical"] = label_colors(out.get("color_typical"))
    out["color_varieties"] = label_colors(out.get("color_varieties"))
    return out


# 统计每种矿物的图片数量与示例图 URL。
#
# 参数:
#     无；固定读取 `mineral_images` 集合。
# 返回:
#     `{英文名: {"count": 图片数, "samples": [URL, ...]}}`。
#     数据由交付包导出写入，路径字段是 storage_path（相对交付根或旧库绝对路径），
#     没有 is_primary，因此按 _id 排序取前 MAX_SAMPLE_IMAGES 张作为示例。
async def _get_image_stats() -> dict[str, dict]:
    coll = get_async_collection("mineral_images")
    count_pipeline = [
        {"$group": {"_id": "$name_en", "count": {"$sum": 1}}},
    ]
    counts_raw = await coll.aggregate(count_pipeline).to_list(length=None)
    counts = {doc["_id"]: doc["count"] for doc in counts_raw}

    # $slice 限制每个分组保留的路径数，避免把全部图片路径拉进内存
    sample_pipeline = [
        {"$sort": {"name_en": 1, "_id": 1}},
        {"$group": {
            "_id": "$name_en",
            "paths": {"$push": "$storage_path"},
        }},
        {"$project": {"paths": {"$slice": ["$paths", MAX_SAMPLE_IMAGES]}}},
    ]
    samples_raw = await coll.aggregate(sample_pipeline).to_list(length=None)

    stats = {}
    for doc in samples_raw:
        name = doc["_id"]
        paths = [p for p in (doc.get("paths") or []) if p]
        # URL 只有序号没有路径，实际文件由 /api/mineral-image 路由解析，
        # 避免把服务器磁盘绝对路径暴露给前端
        sample_urls = [
            f"/api/mineral-image/{name}/{i}"
            for i in range(len(paths[:MAX_SAMPLE_IMAGES]))
        ]
        stats[name] = {"count": counts.get(name, 0), "samples": sample_urls}

    return stats


# 生成大小写不敏感的精确匹配条件。
#
# 读取图鉴的全部条目：矿物本体 + 单独成卡的变种。
#
# 两个集合的文档结构一致（变种把母体物性复制了一份），因此可以合并后统一筛选。
# 变种不写进 minerals 集合，是为了不污染规则匹配与关键词检索——
# 那条链路读的是 minerals 缓存，变种进去会让同物性的条目重复命中、排名失真。
# 返回:
#     两组文档合并后的列表，顺序未保证。
async def _load_atlas_docs() -> list[dict]:
    docs = [doc async for doc in get_async_collection("minerals").find({}, PROJECTION)]
    docs.extend([
        doc async for doc in get_async_collection("varieties").find({}, PROJECTION)
    ])
    return docs


# 分页查询图鉴条目并附带图片统计。
#
# 参数:
#     crystal_system / mineral_class: 中文标签筛选，None 表示不限制。
#     q: 名称关键词，转义后做大小写不敏感的中英文模糊匹配。
#     limit / offset: 分页参数，由路由层的 Query 约束范围。
#     min_image_count: 传入时才做图片数量过滤（0 表示只排除零图条目）。
# 返回:
#     MineralListResponse；total 是过滤后的总数，items 是当前页条目，
#     每条附带 image_count 与最多 3 个示例图 URL。
#
# 筛选放在内存里做：合并两个集合后无法用单条 Mongo 查询表达，
# 而图鉴总量仅 90 条，全量取出再筛的代价可以接受，逻辑也比分阶段拼接更直观。
async def list_minerals(
    crystal_system: Optional[str] = None,
    mineral_class: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    min_image_count: Optional[int] = None,
) -> MineralListResponse:
    image_stats = await _get_image_stats() if min_image_count is not None else {}

    # 前端传的是中文标签，库里两种写法都有；统一折成中文再比，两种写法都能命中
    systems = {label_crystal_system(item) for item in crystal_system_variants(crystal_system)}
    classes = {label_mineral_class(item) for item in mineral_class_variants(mineral_class)}
    pattern = re.compile(re.escape(q), re.IGNORECASE) if q else None

    rows: list[dict] = []
    for doc in await _load_atlas_docs():
        if systems and label_crystal_system(doc.get("crystal_system")) not in systems:
            continue
        if classes and label_mineral_class(doc.get("mineral_class")) not in classes:
            continue
        if pattern and not (
            pattern.search(str(doc.get("name_zh") or ""))
            or pattern.search(str(doc.get("name_en") or ""))
        ):
            continue

        normed = _normalize(doc)
        name_en = normed.get("name_en", "")
        stats = image_stats.get(name_en, {}) if image_stats else {}
        normed["image_count"] = stats.get("count", 0)
        normed["sample_images"] = stats.get("samples", [])
        if min_image_count is not None and normed["image_count"] < min_image_count:
            continue
        rows.append(normed)

    # 不排序时返回顺序不稳定，换筛选条件后卡片会乱跳
    rows.sort(key=lambda item: str(item.get("name_en", "")))
    page = rows[offset : offset + limit]
    return MineralListResponse(
        total=len(rows),
        items=[MineralOut(**item) for item in page],
    )


# 分页返回某个矿物的全部图片 URL。
#
# 参数:
#     name_en: 矿物英文名，精确匹配。
#     limit: 本页数量，由路由层限制在 1-200。
#     offset: 起始序号，与 /api/mineral-image 的序号定义一致（按 _id 升序）。
# 返回:
#     MineralImagesResponse；URL 只含序号，不暴露磁盘路径。
#     没有该矿物时 total 为 0，前端据此提示暂无图片。
async def list_mineral_images(
    name_en: str,
    limit: int = IMAGE_PAGE_SIZE,
    offset: int = 0,
) -> MineralImagesResponse:
    coll = get_async_collection("mineral_images")
    total = await coll.count_documents({"name_en": name_en})
    docs = await coll.find(
        {"name_en": name_en},
        {"_id": 0, "storage_path": 1},
    ).sort("_id", 1).skip(offset).limit(limit).to_list(length=limit)

    images = [
        f"/api/mineral-image/{name_en}/{offset + i}"
        for i, doc in enumerate(docs)
        if doc.get("storage_path")
    ]
    return MineralImagesResponse(
        name_en=name_en,
        total=total,
        images=images,
        has_more=offset + len(docs) < total,
    )


# 按英文名精确查询条目详情，变种与矿物本体共用这套逻辑。
#
# 参数:
#     name_en: 英文名，精确匹配；先查 minerals，未命中再查 varieties。
# 返回:
#     MineralOut；image_count 与最多 3 个示例图 URL 一并返回，
#     知识卡详情靠这 3 张图展示；查无此条目时返回 None，由路由层转成 404。
async def get_mineral(name_en: str) -> Optional[MineralOut]:
    doc = await get_async_collection("minerals").find_one({"name_en": name_en}, PROJECTION)
    if not doc:
        doc = await get_async_collection("varieties").find_one(
            {"name_en": name_en}, PROJECTION
        )
    if not doc:
        return None

    normed = _normalize(doc)
    image_coll = get_async_collection("mineral_images")
    normed["image_count"] = await image_coll.count_documents({"name_en": name_en})
    sample_docs = await image_coll.find(
        {"name_en": name_en},
        {"_id": 0, "storage_path": 1},
    ).sort("_id", 1).limit(MAX_SAMPLE_IMAGES).to_list(length=MAX_SAMPLE_IMAGES)
    normed["sample_images"] = [
        f"/api/mineral-image/{name_en}/{i}"
        for i, sample in enumerate(sample_docs)
        if sample.get("storage_path")
    ]
    return MineralOut(**normed)


# 返回图鉴筛选项的全部可选值。
#
# 参数:
#     无。
# 返回:
#     `{"crystal_systems": [...], "mineral_classes": [...]}`，
#     原始值先映射成中文再去重排序：库里 `monoclinic` 与 `单斜晶系` 是同一项，
#     下拉框里只能出现一次，否则用户选哪一个都会漏掉另一半数据。
async def list_options() -> dict:
    # 变种继承母体的晶系与大类，理论上不会带来新选项；
    # 仍一并取回，将来某个变种自填物性时下拉框不会漏项。
    crystal_systems: list = []
    mineral_classes: list = []
    for name in ("minerals", "varieties"):
        coll = get_async_collection(name)
        crystal_systems.extend(await coll.distinct("crystal_system"))
        mineral_classes.extend(await coll.distinct("mineral_class"))
    return {
        "crystal_systems": unique_labels(crystal_systems, "crystal_system"),
        "mineral_classes": unique_labels(mineral_classes, "mineral_class"),
    }
