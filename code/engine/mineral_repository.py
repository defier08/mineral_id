"""矿物库读取与缓存 — 全项目唯一的矿物文档入口。

矿物数据量小但更新极少，首次读取后常驻进程内存，避免规则匹配和资料检索
各自全表扫描；数据重新导入后重启进程即可生效。
"""

from db.connection import get_collection

_MINERALS: list[dict] | None = None


# 返回全部矿物文档（不含 `_id`）。
#
# 返回:
#     进程内缓存的矿物文档列表；首次调用时从 MongoDB 读取。
def load_minerals() -> list[dict]:
    global _MINERALS
    if _MINERALS is None:
        _MINERALS = list(get_collection("minerals").find({}, {"_id": 0}))
    return _MINERALS
