"""详细解读编排 — 把规则候选与检索资料整理成模型输入。

路由层只负责 SSE 传输；本模块负责“检索什么、怎么拼提示词、调哪个模型”。
"""

from collections.abc import Iterator

from api.schemas import ExplainRequest
from api.services.retrieval_service import (
    SYSTEM_PROMPT,
    build_context_prompt,
    build_messages,
    search_minerals,
)
from engine.identification import answer
from engine.llm_client import stream_chat

EXPLAIN_TOP_K = 3


# 构造交给 Ollama 的完整消息列表。
#
# 参数:
#     request: 本轮提问与最近对话历史。
# 返回:
#     system 置顶、历史居中、本轮提问结尾的消息列表。
def build_explain_messages(request: ExplainRequest) -> list[dict]:
    result = answer(request.question, top_k=EXPLAIN_TOP_K)
    minerals = search_minerals(request.question, top_k=EXPLAIN_TOP_K)
    context = build_context_prompt(minerals, result.results)
    system = SYSTEM_PROMPT.replace("{{CONTEXT}}", context)
    history = [item.model_dump() for item in request.history]
    return build_messages(request.question, history, system)


# 流式产出解读文本片段。
#
# 参数:
#     request: 本轮提问与最近对话历史。
# 返回:
#     逐 token 的文本迭代器；连接 Ollama 失败时由迭代器向外抛出异常，
#     由路由层转换为 SSE `error` 帧。
def stream_explain(request: ExplainRequest) -> Iterator[str]:
    yield from stream_chat(build_explain_messages(request))
