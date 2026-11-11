"""运行时配置 — 唯一需要按机器指定的项：矿物数据交付包的根目录。

交付包导出的 `mineral_images.storage_path` 是相对交付根的正斜杠路径
（如 `processed/images/species/quartz/000001.jpg`），所以不同机器只需把
`MINERAL_DELIVERY_ROOT` 指向各自的交付包目录，不必改动任何数据库记录。
旧库里写死的绝对路径仍直接可用，未配置时不影响本机运行。
"""

import os
from pathlib import Path

ENV_NAME = "MINERAL_DELIVERY_ROOT"


def delivery_root() -> Path | None:
    """取得矿物数据交付包的根目录。

    参数:
        无；从环境变量 `MINERAL_DELIVERY_ROOT` 读取。
    返回:
        已配置时返回展开后的 Path；未配置或值为空时返回 None。
        返回值不保证目录存在，由调用方在拼出具体文件后校验。
    """
    # 去掉批处理配置里可能带上的成对引号
    raw = os.environ.get(ENV_NAME, "").strip().strip('"').strip("'")
    if not raw:
        return None
    return Path(raw).expanduser()
