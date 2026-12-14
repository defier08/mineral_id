"""示例图服务 — 把数据库里的图片序号解析成磁盘文件。

从 minerals_service 拆出：那里只负责查 MongoDB，这里的磁盘路径解析
是另一类职责（文件 I/O），放在一起会让图鉴查询的测试依赖磁盘目录。
"""

from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from api.config import delivery_root
from infra.mongo import get_async_collection


# 把 storage_path 解析成实际磁盘文件。
#
# 参数:
#     storage_path: 数据库里的路径。旧库写的是绝对路径；交付包导出写的是
#         相对交付根的正斜杠路径，如 `processed/images/species/quartz/000001.jpg`。
# 返回:
#     存在的文件 Path。绝对路径直接校验；相对路径拼到环境变量
#     `MINERAL_DELIVERY_ROOT` 指定的交付根下。未配置根目录或文件不存在时返回 None。
def _resolve_storage_path(storage_path: str) -> Optional[Path]:
    path = Path(storage_path)
    if not path.is_absolute():
        root = delivery_root()
        if root is None:
            return None
        path = root / path
    return path if path.is_file() else None


# 把示例图 URL 的序号解析成磁盘上的真实文件路径。
#
# 参数:
#     name_en: 矿物英文名。
#     index: 该矿物图片列表中的序号（按 _id 升序），从 0 开始。
# 返回:
#     存在的文件 Path；查无记录、路径为空、数据根未配置或文件不在磁盘时返回 None。
async def resolve_image_path_async(name_en: str, index: int) -> Optional[Path]:
    coll = get_async_collection("mineral_images")
    docs = await coll.find(
        {"name_en": name_en},
        {"storage_path": 1, "_id": 0},
    ).sort("_id", 1).skip(index).limit(1).to_list(length=1)

    if not docs:
        return None

    sp = docs[0].get("storage_path")
    return _resolve_storage_path(sp) if sp else None
