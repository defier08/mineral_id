"""单次会话的图片句柄与命中矿物 — 模型只拿得到编号，拿不到 base64。

图片内容动辄几十万字符，塞进对话会直接挤爆上下文窗口，所以工具入参只传
`img_1` 这样的短编号，真正的字节放在这里按请求隔离。用 ContextVar 而不是
模块级字典，是因为工具表是进程级单例，模块级状态会被并发请求互相覆盖。

`session_minerals` 同一思路：工具查到哪些矿物，就记在这里，循环结束后交给
接口返回，前端拿它渲染知识卡。让模型自己复述名字不可靠，还会漏。
"""

from contextvars import ContextVar

# image_id -> {"name": 原始文件名, "data": 带前缀的 base64}
session_images: ContextVar[dict[str, dict]] = ContextVar("session_images", default={})

# 本轮命中的矿物摘要，结构同 engine.retrieval.to_reference，去重后最多 3 条
session_minerals: ContextVar[list[dict]] = ContextVar("session_minerals", default=[])

# 知识卡最多展示 3 张，与规则模式 /api/ask 的 top_k 保持一致
MAX_KNOWLEDGE_CARDS = 3


# 把工具命中的矿物按英文名去重后追加进本轮记录。
#
# 参数:
#     items: to_reference 生成的矿物摘要列表，可一次传多条。
# 返回:
#     无返回值；超过 MAX_KNOWLEDGE_CARDS 的部分丢弃，保留先查到的。
def remember_minerals(items: list[dict]) -> None:
    current = list(session_minerals.get())
    seen = {str(item.get("name_en", "")).lower() for item in current}
    for item in items:
        key = str(item.get("name_en", "")).lower()
        if not key or key in seen:
            continue
        current.append(item)
        seen.add(key)
    session_minerals.set(current[:MAX_KNOWLEDGE_CARDS])