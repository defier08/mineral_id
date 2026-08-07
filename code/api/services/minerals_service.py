"""矿物图鉴服务 — 异步读取 MongoDB"""

import re
from pathlib import Path
from typing import Optional

from db.connection import get_async_collection

from api.schemas import MineralListResponse, MineralOut

# 图片数据根目录 — mineral_images 中的 image_path 相对此目录下的 Minerals_2023 子目录
DATA_ROOT = Path(r"D:\智能体\data\MineralDataSet")
BIGLIB_DIR = DATA_ROOT / "Minerals_2023"

# 每矿物返回的示例图数量
MAX_SAMPLE_IMAGES = 3


def _escape_regex(text: str) -> str:
    """转义正则特殊字符，防止正则注入"""
    return re.escape(text)


# 需要返回给前端的字段（排除 _id）
PROJECTION = {field: 1 for field in MineralOut.model_fields.keys()}  # 字段投影（1=包含）
PROJECTION["_id"] = 0                                                  # 排除 _id


def _normalize(doc: dict) -> dict:
    """补齐缺失字段，确保符合 MineralOut 模型（桩文档缺字段时兜底，不抛错）"""
    out = {}
    for k, field in MineralOut.model_fields.items():
        v = doc.get(k)
        if v is None:
            if k == "name_zh":
                # 桩文档中文名缺失时，兜底用英文名显示，避免图鉴崩溃
                v = doc.get("name_en") or ""
            elif field.annotation is str:
                v = ""
            elif field.annotation is int:
                v = 0
            elif field.annotation in (list[str], Optional[list[str]]):
                v = []
            # 其余 Optional 字段保持 None
        out[k] = v
    return out


async def _get_image_stats() -> dict[str, dict]:
    """从 mineral_images 集合获取每种矿物的图片数量和示例图 URL

    注：实际数据由 build_dataset.py 写入，字段为 storage_path（绝对路径），
    没有 is_primary 字段，因此直接取每种矿物的前 MAX_SAMPLE_IMAGES 张图。
    """
    coll = get_async_collection("mineral_images")
    # 按矿物名聚合图片数量
    count_pipeline = [
        {"$group": {"_id": "$name_en", "count": {"$sum": 1}}},
    ]
    counts_raw = await coll.aggregate(count_pipeline).to_list(length=None)
    counts = {doc["_id"]: doc["count"] for doc in counts_raw}

    # 取每种矿物的前 MAX_SAMPLE_IMAGES 张图（按 _id 排序稳定）
    # 仅取 storage_path 字段，并用 $slice 限制数组长度，避免内存过大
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
        # 过滤无效路径，构造示例图 URL
        paths = [p for p in (doc.get("paths") or []) if p]
        sample_urls = [
            f"/api/mineral-image/{name}/{i}"
            for i in range(len(paths[:MAX_SAMPLE_IMAGES]))
        ]
        stats[name] = {"count": counts.get(name, 0), "samples": sample_urls}

    return stats


async def resolve_image_path_async(name_en: str, index: int) -> Optional[Path]:
    """按矿物英文名和索引返回示例图磁盘绝对路径

    数据由 build_dataset.py 写入，使用 storage_path（绝对路径）。
    """
    coll = get_async_collection("mineral_images")
    docs = await coll.find(
        {"name_en": name_en},
        {"storage_path": 1, "_id": 0},
    ).sort("_id", 1).skip(index).limit(1).to_list(length=1)

    if not docs:
        return None

    sp = docs[0].get("storage_path")
    if sp and Path(sp).exists():
        return Path(sp)
    return None


async def list_minerals(
    crystal_system: Optional[str] = None,
    mineral_class: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    min_image_count: Optional[int] = None,
) -> MineralListResponse:
    """查询矿物列表，支持按晶系/大类/关键字筛选，可选按图片数量过滤"""
    query: dict = {}                     # MongoDB 查询条件
    if crystal_system:
        query["crystal_system"] = crystal_system
    if mineral_class:
        query["mineral_class"] = mineral_class
    if q:
        # 转义正则特殊字符，防止注入
        safe_q = _escape_regex(q)        # 转义后的安全关键词
        query["$or"] = [
            {"name_zh": {"$regex": safe_q, "$options": "i"}},   # 中文模糊匹配
            {"name_en": {"$regex": safe_q, "$options": "i"}},   # 英文模糊匹配
        ]

    # 获取图片统计（仅在需要时）
    image_stats = await _get_image_stats() if min_image_count is not None else {}

    # 如果需要按图片数量过滤，先获取所有矿物名再过滤
    if min_image_count is not None:
        coll = get_async_collection("minerals")
        # 获取满足基本查询条件的矿物名列表
        all_docs = await coll.find(query, {"name_en": 1, "_id": 0}).to_list(length=None)
        valid_names = [
            d["name_en"] for d in all_docs
            if image_stats.get(d["name_en"], {}).get("count", 0) >= min_image_count
        ]
        if not valid_names:
            return MineralListResponse(total=0, items=[])
        # 用过滤后的名单重新查询
        query["name_en"] = {"$in": valid_names}
        total = len(valid_names)
        cursor = coll.find(query, PROJECTION).skip(offset).limit(limit)
        docs = await cursor.to_list(length=limit)
    else:
        coll = get_async_collection("minerals")
        total = await coll.count_documents(query)
        cursor = coll.find(query, PROJECTION).skip(offset).limit(limit)
        docs = await cursor.to_list(length=limit)

    # 构建响应，附加图片统计
    items = []
    for d in docs:
        normed = _normalize(d)
        name_en = normed.get("name_en", "")
        stats = image_stats.get(name_en, {}) if image_stats else {}
        normed["image_count"] = stats.get("count", 0)
        normed["sample_images"] = stats.get("samples", [])
        items.append(MineralOut(**normed))

    return MineralListResponse(total=total, items=items)


async def get_mineral(name_en: str) -> Optional[MineralOut]:
    """按英文名精确查询矿物详情"""
    coll = get_async_collection("minerals")
    doc = await coll.find_one({"name_en": name_en}, PROJECTION)   # 单条查询
    if not doc:
        return None
    return MineralOut(**_normalize(doc))


async def list_options() -> dict:
    """返回筛选项的可选值（晶系、矿物大类）"""
    coll = get_async_collection("minerals")
    crystal_systems = await coll.distinct("crystal_system")   # 所有晶系去重列表
    mineral_classes = await coll.distinct("mineral_class")    # 所有矿物大类去重列表
    return {
        "crystal_systems": sorted([c for c in crystal_systems if c]),
        "mineral_classes": sorted([c for c in mineral_classes if c]),
    }
