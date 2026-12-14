"""Ollama 流式调用 — 只保留问答解读需要的接口。

提速要点：keep_alive 让模型常驻，避免每次冷加载；num_ctx 限制上下文长度以
缩短预填充；num_predict 限制生成长度，避免长篇回复拖慢收尾。
"""

import json
import urllib.request
import urllib.error
from typing import Iterator

OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen3:14b"

# -1（整数）= 永不卸载：本地单用户场景，避免闲置后第一次提问重新加载模型（实测约 9 秒）。
# 必须传整数：Ollama 会拒绝字符串 "-1"（HTTP 400）。
KEEP_ALIVE = -1
NUM_CTX = 2048
DEFAULT_MAX_TOKENS = 400


# 构造流式请求体。
#
# 参数:
#     messages: 完整对话，首位应为精简后的 system 提示词。
#     model: Ollama 模型名。
#     temperature: 采样温度，0.3 兼顾稳定与自然。
#     max_tokens: 生成上限，直接决定长回复的收尾速度。
# 返回:
#     UTF-8 编码的 JSON 字节串。
def _build_body(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.3,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    stream: bool = True,
    tools: list[dict] | None = None,
) -> bytes:
    body = {
        "model": model,
        "messages": messages,
        "stream": stream,
        "think": False,
        "keep_alive": KEEP_ALIVE,
        "options": {
            "temperature": temperature,
            "num_ctx": NUM_CTX,
            "num_predict": max_tokens,
        },
    }
    if tools:
        body["tools"] = tools
    return json.dumps(body).encode("utf-8")


# 非流式调用，供 ReAct Agent 解析工具调用。
#
# 参数:
#     messages: 完整对话列表，首位应为 system 提示词。
#     tools: OpenAI 风格的 function schema 列表；为空时不带 tools 字段。
#     timeout: 等待完整响应的秒数。
# 返回:
#     含 content、message、tool_calls 与原始响应的字典。
# 抛出:
#     ConnectionError：连不上 Ollama。
def chat(
    messages: list[dict],
    tools: list[dict] | None = None,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.3,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: int = 90,
) -> dict:
    body = _build_body(
        messages,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        stream=False,
        tools=tools,
    )
    req = urllib.request.Request(
        OLLAMA_URL,
        data=body,
        headers={"Content-Type": "application/json"},
    )

    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.URLError as error:
        raise ConnectionError(f"无法连接 Ollama ({OLLAMA_URL}): {error}") from error

    with resp:
        data = json.loads(resp.read().decode("utf-8"))

    message = data.get("message") or {}
    calls = []
    for call in message.get("tool_calls") or []:
        function = call.get("function") or {}
        arguments = function.get("arguments") or {}
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                arguments = {}
        calls.append({
            "id": call.get("id"),
            "function": {
                "name": function.get("name", ""),
                "arguments": arguments,
            },
        })

    return {
        "content": message.get("content") or "",
        "message": {**message, "tool_calls": calls},
        "tool_calls": calls,
        "raw": data,
    }


# 流式提问，逐 token 产出回复。
#
# 参数:
#     messages: 完整对话列表，需自行在首位放 system 消息。
#     model: Ollama 模型名。
#     temperature: 采样温度。
#     max_tokens: 生成上限，默认 400 token。
#     timeout: 连接超时秒数；输出受限后无需放宽到数分钟。
# 返回:
#     产出文本片段的迭代器；遇到 `done: true` 帧结束，坏帧直接跳过。
# 抛出:
#     ConnectionError：连不上 Ollama（在首次迭代时抛出）。
def stream_chat(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.3,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: int = 90,
) -> Iterator[str]:
    body = _build_body(messages, model=model, temperature=temperature, max_tokens=max_tokens)

    req = urllib.request.Request(
        OLLAMA_URL,
        data=body,
        headers={"Content-Type": "application/json"},
    )

    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.URLError as e:
        raise ConnectionError(f"无法连接 Ollama ({OLLAMA_URL}): {e}") from e

    with resp:
        # Ollama 流式响应是逐行 NDJSON，每行一个含增量 content 的对象
        for raw_line in resp:
            if not raw_line:
                continue
            try:
                data = json.loads(raw_line.decode("utf-8"))
            except json.JSONDecodeError:
                continue
            if data.get("done"):
                break
            content = data.get("message", {}).get("content", "")
            if content:
                yield content
