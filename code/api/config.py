"""运行时配置 — 唯一需要按机器指定的项：矿物数据交付包的根目录。

交付包导出的 `mineral_images.storage_path` 是相对交付根的正斜杠路径
（如 `processed/images/species/quartz/000001.jpg`），所以不同机器只需把
`MINERAL_DELIVERY_ROOT` 指向各自的交付包目录，不必改动任何数据库记录。
旧库里写死的绝对路径仍直接可用，未配置时不影响本机运行。

读取顺序：先看环境变量，没有再读项目根目录的 `.env.local`（按 UTF-8 解析）。
由 Python 自己读文件，是因为中文 Windows 双击 bat 时命令行按 GBK 解析，
UTF-8 文件里的中文路径会读不出来；手动执行 uvicorn 时也能直接生效。
"""

import os
from pathlib import Path

ENV_NAME = "MINERAL_DELIVERY_ROOT"
# 项目根目录是 code/，本文件位于 code/api/，所以向上取两级
ENV_FILE = Path(__file__).resolve().parent.parent / ".env.local"


# 从 `.env.local` 里找出指定变量对应的值。
#
# 参数:
#     name: 变量名，如 `MINERAL_DELIVERY_ROOT`。
# 返回:
#     去掉首尾空白与成对引号后的值；文件不存在或没有这一行时返回空串。
def _read_env_file(name: str) -> str:
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return ""
    for line in lines:
        key, separator, value = line.partition("=")
        if separator and key.strip() == name:
            return value.strip().strip('"').strip("'")
    return ""


# 取得矿物数据交付包的根目录。
#
# 参数:
#     无；先读环境变量 `MINERAL_DELIVERY_ROOT`，未设置时读 `.env.local`。
# 返回:
#     已配置时返回展开后的 Path；两处都没有或值为空时返回 None。
#     返回值不保证目录存在，由调用方在拼出具体文件后校验。
def delivery_root() -> Path | None:
    raw = os.environ.get(ENV_NAME, "").strip() or _read_env_file(ENV_NAME)
    if not raw:
        return None
    return Path(raw).expanduser()
