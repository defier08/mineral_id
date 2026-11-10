"""聊天路由 — POST /api/chat（SSE 流式，RAG 检索 + 本地 LLM）

响应事件：
    context  检索到的参考矿物
    message  逐 token 回复
    error    连接或推理失败
    done     结束
"""

import json
from collections.abc import Iterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from api.schemas import ChatRequest
from api.services.chat_service import (
    MINERAL_EXPERT_SYSTEM,
    build_context_prompt,
    build_ollama_messages,
    search_minerals,
)
from engine.llm_client import stream_chat

router = APIRouter(prefix="/api/chat", tags=["chat"])

# 前端参考矿物面板需要的文本字段；硬度字段单独处理，允许为 null
CONTEXT_TEXT_FIELDS = (
    "name_zh", "name_en", "formula", "mineral_class", "crystal_system",
    "streak", "luster",
)


def sse(event: str, payload: dict) -> str:
    """把一条数据序列化成单个 SSE 帧。

    参数:
        event: 事件名，取 context / message / error / done。
        payload: 写入 data 行的字典，JSON 保留中文原文不转义。
    返回:
        单个文本帧：一行 `event:`、一行 `data:`，最后以空行结束。
    """
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def latest_question(messages) -> str:
    """取最后一条用户消息的文本，用作 RAG 检索词。

    参数:
        messages: ChatMessage 列表（Pydantic 模型），按对话时间正序。
    返回:
        最后一条 user 消息的 content；没有用户消息时返回空串。
    """
    for message in reversed(messages):
        if message.role == "user":
            return message.content
    return ""


def context_item(mineral: dict) -> dict:
    """把一条矿物文档裁剪成前端参考面板需要的字段。

    参数:
        mineral: MongoDB 矿物文档字典。
    返回:
        只含 CONTEXT_TEXT_FIELDS 与两个硬度字段的字典；文本字段缺值补空串，
        硬度保留 null，前端据此显示「—」或「?」。
    """
    item = {name: mineral.get(name, "") for name in CONTEXT_TEXT_FIELDS}
    item["hardness_min"] = mineral.get("hardness_min")
    item["hardness_max"] = mineral.get("hardness_max")
    return item


@router.post("")
def post_chat(request: ChatRequest) -> StreamingResponse:
    """按最新提问检索矿物资料，再流式返回模型回复。

    参数:
        request: 多轮消息列表与可选的 system 提示词。
    返回:
        text/event-stream 响应，事件依次为 context → message* → done；
        连接 Ollama 失败时改为发送一条 error 事件。
    抛出:
        HTTPException 400：消息列表里没有任何 user 角色消息。
    """
    if not any(message.role == "user" for message in request.messages):
        raise HTTPException(status_code=400, detail="至少包含一条用户消息")

    minerals = search_minerals(latest_question(request.messages), top_k=5)
    # system 提示词中的 {{CONTEXT}} 是检索结果占位符，替换后再交给 Ollama
    system_prompt = (request.system or MINERAL_EXPERT_SYSTEM).replace(
        "{{CONTEXT}}", build_context_prompt(minerals)
    )
    conversation = build_ollama_messages(
        [message.model_dump() for message in request.messages], system_prompt
    )
    context = [context_item(mineral) for mineral in minerals]

    def events() -> Iterator[str]:
        """产出本次对话的 SSE 帧序列。

        返回:
            字符串生成器，依次产出 context → message* → done 帧；
            连接失败时改为 error 帧后结束。生成器在响应开始后才真正执行，
            所以流式过程中的故障只能写进事件流，无法再用 HTTP 状态码表达。
        """
        yield sse("context", {"type": "context", "minerals": context})
        try:
            for token in stream_chat(conversation):
                yield sse("message", {"type": "message", "content": token})
        except ConnectionError as error:
            # 流式响应已经开始，HTTP 状态码无法再改，只能把故障写进事件流
            yield sse("error", {"type": "error", "message": str(error)})
            return
        yield sse("done", {"type": "done"})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁止 Nginx 缓冲，否则 token 会被攒着一次发出
        },
    )
