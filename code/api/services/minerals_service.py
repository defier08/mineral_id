"""矿物图鉴服务 — 异步读取 MongoDB"""

import re
from typing import Optional, get_origin

from infra.mongo import get_async_collection

from engine.mineral_labels import (
    crystal_system_variants, label_crystal_system, label_luster,
    label_mineral_class, label_streak, mineral_class_variants, unique_labels,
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
            elif get_origin(field.annotation) is list:
                v = []
            # 其余 Optional 字段保持 None
        out[k] = v

    # 库内中英文写法混存，出口统一成中文，前端与下拉框才对得上
    out["crystal_system"] = label_crystal_system(out.get("crystal_system"))
    out["mineral_class"] = label_mineral_class(out.get("mineral_class"))
    out["streak"] = label_streak(out.get("streak"))
    out["luster"] = label_luster(out.get("luster"))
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
# 库里的分类值大小写不统一（`tectosilicate (K-feldspar)` 带大写 K），
# 用 $in 精确匹配会漏掉，所以折成正则字面量；锚定首尾避免前缀误命中。
# 注意必须传编译好的 pattern，`{"$regex": ...}` 文档放进 $in 会被 Mongo 拒绝
# （cannot nest $ under $in）。
def _exact(value: str) -> re.Pattern:
    return re.compile(f"^{re.escape(value)}$", re.IGNORECASE)


# 分页查询矿物列表并附带图片统计。
#
# 参数:
#     crystal_system / mineral_class: 精确筛选，None 表示不限制。
#     q: 名称关键词，转义后做大小写不敏感的中英文模糊匹配。
#     limit / offset: 分页参数，由路由层的 Query 约束范围。
#     min_image_count: 传入时才做图片数量过滤；因为图片数不在 minerals
#         集合里，需要先取全量名字再回查，开销较大。
# 返回:
#     MineralListResponse；total 是过滤后的总数，items 是当前页条目，
#     每条附带 image_count 与最多 3 个示例图 URL。
async def list_minerals(
    crystal_system: Optional[str] = None,
    mineral_class: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    min_image_count: Optional[int] = None,
) -> MineralListResponse:
    query: dict = {}
    # 前端传的是中文标签，库里两种写法都有，展开成 $in 才不会漏
    systems = crystal_system_variants(crystal_system)
    if systems:
        query["crystal_system"] = {"$in": [_exact(item) for item in systems]}
    classes = mineral_class_variants(mineral_class)
    if classes:
        query["mineral_class"] = {"$in": [_exact(item) for item in classes]}
    if q:
        # 转义用户输入，避免 `.*` 等被当作正则执行
        safe_q = re.escape(q)
        query["$or"] = [
            {"name_zh": {"$regex": safe_q, "$options": "i"}},
            {"name_en": {"$regex": safe_q, "$options": "i"}},
        ]

    image_stats = await _get_image_stats() if min_image_count is not None else {}

    coll = get_async_collection("minerals")
    if min_image_count is not None:
        # 两阶段查询：先按图片数筛出合格的英文名，再用 $in 走分页
        all_docs = await coll.find(query, {"name_en": 1, "_id": 0}).to_list(length=None)
        valid_names = [
            d["name_en"] for d in all_docs
            if image_stats.get(d["name_en"], {}).get("count", 0) >= min_image_count
        ]
        if not valid_names:
            return MineralListResponse(total=0, items=[])
        query["name_en"] = {"$in": valid_names}
        total = len(valid_names)
        # 不排序时 Mongo 的返回顺序不稳定，换筛选条件后卡片会乱跳
        cursor = coll.find(query, PROJECTION).sort("name_en", 1).skip(offset).limit(limit)
        docs = await cursor.to_list(length=limit)
    else:
        total = await coll.count_documents(query)
        cursor = coll.find(query, PROJECTION).sort("name_en", 1).skip(offset).limit(limit)
        docs = await cursor.to_list(length=limit)

    items = []
    for d in docs:
        normed = _normalize(d)
        name_en = normed.get("name_en", "")
        stats = image_stats.get(name_en, {}) if image_stats else {}
        normed["image_count"] = stats.get("count", 0)
        normed["sample_images"] = stats.get("samples", [])
        items.append(MineralOut(**normed))

    return MineralListResponse(total=total, items=items)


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


# 按英文名精确查询矿物详情。
#
# 参数:
#     name_en: 矿物英文名，精确匹配。
# 返回:
#     MineralOut；image_count 与最多 3 个示例图 URL 一并返回，
#     知识卡详情靠这 3 张图展示；查无此矿物时返回 None，由路由层转成 404。
async def get_mineral(name_en: str) -> Optional[MineralOut]:
    coll = get_async_collection("minerals")
    doc = await coll.find_one({"name_en": name_en}, PROJECTION)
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
    coll = get_async_collection("minerals")
    crystal_systems = await coll.distinct("crystal_system")
    mineral_classes = await coll.distinct("mineral_class")
    return {
        "crystal_systems": unique_labels(crystal_systems, "crystal_system"),
        "mineral_classes": unique_labels(mineral_classes, "mineral_class"),
    }
