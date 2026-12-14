"""单次会话的图片句柄 — 模型只拿得到编号，拿不到 base64。

图片内容动辄几十万字符，塞进对话会直接挤爆上下文窗口，所以工具入参只传
`img_1` 这样的短编号，真正的字节放在这里按请求隔离。用 ContextVar 而不是
模块级字典，是因为工具表是进程级单例，模块级状态会被并发请求互相覆盖。
"""

from contextvars import ContextVar

# image_id -> {"name": 原始文件名, "data": 带前缀的 base64}
session_images: ContextVar[dict[str, dict]] = ContextVar("session_images", default={})