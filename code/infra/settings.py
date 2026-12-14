"""运行时配置读取 — 环境变量优先，其次项目根目录的 `.env.local`。

放在 infra 层是因为 api 与 infra 都要用：api 要知道交付包路径，infra 要知道
模型服务和密钥。由 Python 自己读文件，是因为中文 Windows 双击 bat 时命令行按
GBK 解析，UTF-8 文件里的中文路径和密钥会读不出来。

结果在进程内缓存，改完 `.env.local` 需要重启服务才生效。
"""

import os
from pathlib import Path

# 项目根目录是 code/，本文件位于 code/infra/，所以向上取两级
ENV_FILE = Path(__file__).resolve().parent.parent / ".env.local"

_CACHE: dict[str, str] = {}


# 从 `.env.local` 里找出指定变量对应的值。
#
# 参数:
#     name: 变量名，如 `LLM_API_KEY`。
# 返回:
#     去掉首尾空白与成对引号后的值；文件不存在或没有这一行时返回空串。
def _read_env_file(name: str) -> str:
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return ""
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, value = stripped.partition("=")
        if separator and key.strip() == name:
            return value.strip().strip('"').strip("'")
    return ""


# 读取一个配置项，环境变量优先于 `.env.local`。
#
# 参数:
#     name: 变量名。
#     default: 两处都没有时返回的值。
# 返回:
#     字符串值；空串也按“未配置”处理，回落到 default。
def env_value(name: str, default: str = "") -> str:
    if name in _CACHE:
        return _CACHE[name]
    raw = os.environ.get(name, "").strip() or _read_env_file(name)
    _CACHE[name] = raw or default
    return _CACHE[name]


# 读取整数配置项，解析失败时返回默认值。
def env_int(name: str, default: int) -> int:
    raw = env_value(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


# 读取布尔配置项，接受 1/true/yes/on 四种写法。
def env_bool(name: str, default: bool = False) -> bool:
    raw = env_value(name).lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


# 清空缓存，仅测试或运行期改配置时使用。
def clear_cache() -> None:
    _CACHE.clear()