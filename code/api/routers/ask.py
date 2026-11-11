"""问答路由 — POST /api/ask（结构化结果）与 POST /api/explain（流式解读）

两件事刻意分开：ask 不碰模型，几百毫秒返回候选与依据；只有用户主动要求
详细解读时才走 explain 调用本地 LLM，把等待变成可选项。
"""

import json
from collections.abc import Iterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from api.schemas import AskRequest, AskResponse, ExplainRequest
from api.services.ask_service import ask
from api.services.chat_service import (
    SYSTEM_PROMPT, build_context_prompt, build_messages, search_minerals,
)
from engine.identification import answer
from engine.llm_client import stream_chat

router = APIRouter(prefix="/api", tags=["ask"])


def sse(event: str, payload: dict) -> str:
    """把一条数据序列化成单个 SSE 帧。

    参数:
        event: 事件名，取 message / error / done。
        payload: 写入 data 行的字典，JSON 保留中文原文不转义。
    返回:
        单个文本帧：一行 `event:`、一行 `data:`，最后以空行结束。
    """
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/ask", response_model=AskResponse)
def post_ask(request: AskRequest) -> AskResponse:
    """按一句提问返回候选矿物、命中依据与模板化结论。

    参数:
        request: 提问文本与可选的图片/光谱附件，无任何匹配参数。
    返回:
        AskResponse；全程不调用 LLM，实测在百毫秒量级。
    """
    return ask(request)


@router.post("/explain")
def post_explain(request: ExplainRequest) -> StreamingResponse:
    """按需生成本地 LLM 的白话解读。

    参数:
        request: 本轮提问与最近对话历史。
    返回:
        text/event-stream 响应，事件依次为 message* → done；
        连接 Ollama 失败时改为一条 error 事件。
    """
    result = answer(request.question, top_k=3)
    minerals = search_minerals(request.question, top_k=3)
    context = build_context_prompt(minerals, result.results)
    system = SYSTEM_PROMPT.replace("{{CONTEXT}}", context)
    history = [item.model_dump() for item in request.history]
    conversation = build_messages(request.question, history, system)

    def events() -> Iterator[str]:
        """产出解读流的 SSE 帧序列；生成器在响应开始后才真正执行。

        返回:
            字符串生成器，逐 token 产出 message 帧，最后产出 done 帧。
        """
        try:
            for token in stream_chat(conversation):
                yield sse("message", {"type": "message", "content": token})
        except ConnectionError as error:
            # 流已开始，故障只能写进事件流，无法再用 HTTP 状态码表达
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
