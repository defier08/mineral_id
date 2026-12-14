"""运行时配置 — 唯一需要按机器指定的项：矿物数据交付包的根目录。

交付包导出的 `mineral_images.storage_path` 是相对交付根的正斜杠路径
（如 `processed/images/species/quartz/000001.jpg`），所以不同机器只需把
`MINERAL_DELIVERY_ROOT` 指向各自的交付包目录，不必改动任何数据库记录。
旧库里写死的绝对路径仍直接可用，未配置时不影响本机运行。

读取顺序：先看环境变量，没有再读项目根目录的 `.env.local`（按 UTF-8 解析）。
具体读取逻辑在 `infra/settings.py`，api 与 infra 共用同一份实现。
"""

from pathlib import Path

from infra.settings import env_value

ENV_NAME = "MINERAL_DELIVERY_ROOT"


# 取得矿物数据交付包的根目录。
#
# 参数:
#     无；先读环境变量 `MINERAL_DELIVERY_ROOT`，未设置时读 `.env.local`。
# 返回:
#     已配置时返回展开后的 Path；两处都没有或值为空时返回 None。
#     返回值不保证目录存在，由调用方在拼出具体文件后校验。
def delivery_root() -> Path | None:
    raw = env_value(ENV_NAME)
    if not raw:
        return None
    return Path(raw).expanduser()