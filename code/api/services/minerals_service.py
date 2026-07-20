"""矿物图鉴服务 — 异步读取 MongoDB"""

import re
from typing import Optional

from db.connection import get_async_collection

from api.schemas import MineralListResponse, MineralOut


def _escape_regex(text: str) -> str:
    """转义正则特殊字符，防止正则注入"""
    return re.escape(text)


# 需要返回给前端的字段（排除 _id）
PROJECTION = {field: 1 for field in MineralOut.model_fields.keys()}  # 字段投影（1=包含）
PROJECTION["_id"] = 0                                                  # 排除 _id


def _normalize(doc: dict) -> dict:
    """补齐缺失字段，确保符合 MineralOut 模型"""
    out = {k: doc.get(k) for k in MineralOut.model_fields.keys()}   # 按 schema 提取字段
    # 列表字段确保非 None
    for k, v in out.items():
        if v is None and MineralOut.model_fields[k].annotation in (list[str], Optional[list[str]]):
            out[k] = []
    return out


async def list_minerals(
    crystal_system: Optional[str] = None,
    mineral_class: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> MineralListResponse:
    """查询矿物列表，支持按晶系/大类/关键字筛选"""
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

    coll = get_async_collection("minerals")   # 异步集合
    total = await coll.count_documents(query) # 匹配总数
    cursor = coll.find(query, PROJECTION).skip(offset).limit(limit)  # 分页游标
    docs = await cursor.to_list(length=limit) # 当前页文档列表
    items = [MineralOut(**_normalize(d)) for d in docs]   # 转换为响应模型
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
