"""模型调用 — 本地 Ollama 与 OpenAI 兼容云端接口的统一入口。

用 `LLM_PROVIDER` 切换，默认 `ollama`，填 `openai` 即走云端；两边的请求体、
工具调用结构和流式帧格式都不同，在这里吸收掉，上层 `agent/loop.py` 不需要区分。

本地（ollama）的提速要点：keep_alive 让模型常驻，避免每次冷加载；num_ctx 限制
上下文长度以缩短预填充；num_predict 限制生成长度，避免长篇回复拖慢收尾。
云端（openai）由服务端管理上下文与显存，不再传这些 Ollama 专有参数。
"""

import json
import urllib.error
import urllib.request
from typing import Any, Iterator

from infra.settings import env_value

DEFAULT_OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_OLLAMA_MODEL = "qwen3:14b"
DEFAULT_OPENAI_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_OPENAI_MODEL = "deepseek-chat"

# -1（整数）= 永不卸载：本地单用户场景，避免闲置后第一次提问重新加载模型（实测约 9 秒）。
# 必须传整数：Ollama 会拒绝字符串 "-1"（HTTP 400）。
KEEP_ALIVE = -1
NUM_CTX = 2048
DEFAULT_MAX_TOKENS = 400
# 云端生成速度快、按 token 计费但不按时间计费，400 会把完整的鉴定说明截断，
# 实测 593 字的中文表格在 400 token 处断在句子中间。留足余量给长回答。
DEFAULT_CLOUD_MAX_TOKENS = 1200


# 取当前服务合适的生成上限：本地模型受速度限制，云端可以给足。
def _default_max_tokens() -> int:
    return DEFAULT_CLOUD_MAX_TOKENS if _provider() == "openai" else DEFAULT_MAX_TOKENS


# 当前使用的模型服务：`ollama` 或 `openai`。
def _provider() -> str:
    value = env_value("LLM_PROVIDER", "ollama").strip().lower()
    return "openai" if value in {"openai", "api", "cloud"} else "ollama"


# 取当前服务对应的模型名，调用方显式传参时以传入值为准。
#
# 两个来源的模型名分开读：共用 `LLM_MODEL` 时，为云端填的 deepseek-chat
# 会在切回本地后原样发给 Ollama，直接 404 model not found。
def _resolve_model(model: str | None) -> str:
    if model:
        return model
    if _provider() == "openai":
        return env_value("LLM_MODEL", DEFAULT_OPENAI_MODEL)
    return env_value("LLM_OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)


# 取聊天接口地址：Ollama 是 `/api/chat`，云端是 `{base}/chat/completions`。
def _endpoint() -> str:
    if _provider() == "ollama":
        return env_value("LLM_OLLAMA_URL", DEFAULT_OLLAMA_URL)
    base = env_value("LLM_BASE_URL", DEFAULT_OPENAI_BASE_URL).rstrip("/")
    return f"{base}/chat/completions"


# 构造请求头，云端需要 Bearer 令牌。
def _headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if _provider() == "openai":
        key = env_value("LLM_API_KEY")
        if not key:
            raise RuntimeError(
                "未配置 LLM_API_KEY：在 .env.local 里填写云端接口密钥，"
                "或把 LLM_PROVIDER 改回 ollama 使用本地模型"
            )
        headers["Authorization"] = f"Bearer {key}"
    return headers


# 云端要求工具调用的 arguments 是 JSON 字符串，本地 Ollama 收对象即可。
#
# 历史消息里的 assistant 轮次带着上一轮的工具调用，参数在这里还是 dict，
# 直接回传云端会 400，所以按 provider 转成字符串。
def _prepare_messages(messages: list[dict], provider: str) -> list[dict]:
    if provider != "openai":
        return messages
    prepared = []
    for message in messages:
        calls = message.get("tool_calls")
        if not calls:
            prepared.append(message)
            continue
        normalized = []
        for call in calls:
            function = call.get("function") or {}
            arguments = function.get("arguments")
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments or {}, ensure_ascii=False)
            normalized.append({
                "id": call.get("id") or "",
                "type": "function",
                "function": {"name": function.get("name", ""), "arguments": arguments},
            })
        prepared.append({**message, "tool_calls": normalized})
    return prepared


# 构造请求体。
#
# 参数:
#     messages: 完整对话，首位应为精简后的 system 提示词。
#     model: 模型名；为空时按 provider 从配置读取。
#     temperature: 采样温度，0.3 兼顾稳定与自然。
#     max_tokens: 生成上限，直接决定长回复的收尾速度；为空时按 provider 取默认值。
#     stream: 是否流式。
#     tools: OpenAI 风格的 function schema 列表；为空时不带 tools 字段。
# 返回:
#     UTF-8 编码的 JSON 字节串。
def _build_body(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int | None = None,
    stream: bool = True,
    tools: list[dict] | None = None,
) -> bytes:
    provider = _provider()
    if max_tokens is None:
        max_tokens = _default_max_tokens()
    if provider == "openai":
        body: dict[str, Any] = {
            "model": _resolve_model(model),
            "messages": _prepare_messages(messages, provider),
            "stream": stream,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
    else:
        body = {
            "model": _resolve_model(model),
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


# 发一次非流式请求，返回解析后的 JSON。
#
# 抛出:
#     ConnectionError：网络不可达或连接被拒绝。
#     RuntimeError：对方返回 4xx/5xx，或响应不是合法 JSON。
def _post(body: bytes, timeout: int) -> dict:
    endpoint = _endpoint()
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers=_headers(),
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            detail = error.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            detail = ""
        raise RuntimeError(f"模型接口返回 {error.code}（{endpoint}）：{detail}") from error
    except urllib.error.URLError as error:
        raise ConnectionError(f"无法连接模型服务（{endpoint}）：{error}") from error
    try:
        return json.loads(payload)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"模型接口返回了非 JSON 内容（{endpoint}）：{payload[:200]}") from error


# 把不同 provider 的响应归一到同一形状：content + 干净的 assistant 消息 + 调用列表。
#
# 参数:
#     data: 原始响应 JSON。
# 返回:
#     content、message、tool_calls、raw 四个键；message 可直接塞回 messages。
def _normalize_response(data: dict) -> dict:
    if _provider() == "openai":
        choice = (data.get("choices") or [{}])[0] or {}
        raw_message = choice.get("message") or {}
        raw_calls = raw_message.get("tool_calls") or []
    else:
        raw_message = data.get("message") or {}
        raw_calls = raw_message.get("tool_calls") or []

    calls = []
    for call in raw_calls:
        function = call.get("function") or {}
        arguments = function.get("arguments") or {}
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments) if arguments.strip() else {}
            except json.JSONDecodeError:
                arguments = {}
        if not isinstance(arguments, dict):
            arguments = {}
        calls.append({
            "id": call.get("id"),
            "type": "function",
            "function": {
                "name": function.get("name", ""),
                "arguments": arguments,
            },
        })

    content = raw_message.get("content") or ""
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = calls
    return {
        "content": content,
        "message": message,
        "tool_calls": calls,
        "raw": data,
    }


# 非流式调用，供 ReAct Agent 解析工具调用。
#
# 参数:
#     messages: 完整对话列表，首位应为 system 提示词。
#     tools: OpenAI 风格的 function schema 列表；为空时不带 tools 字段。
#     model: 模型名；为空时用配置里的默认值。
#     timeout: 等待完整响应的秒数。
# 返回:
#     含 content、message、tool_calls 与原始响应的字典。
# 抛出:
#     ConnectionError：连不上模型服务。
#     RuntimeError：接口报错或未配置密钥。
def chat(
    messages: list[dict],
    tools: list[dict] | None = None,
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int | None = None,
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
    return _normalize_response(_post(body, timeout))


# 流式提问，逐 token 产出回复。
#
# 参数:
#     messages: 完整对话列表，需自行在首位放 system 消息。
#     model: 模型名；为空时用配置里的默认值。
#     temperature: 采样温度。
#     max_tokens: 生成上限，默认 400 token。
#     timeout: 连接超时秒数；输出受限后无需放宽到数分钟。
# 返回:
#     产出文本片段的迭代器。本地解析 NDJSON，云端解析 SSE 的 `data:` 帧，
#     两者都以结束标记收尾，坏帧直接跳过。
# 抛出:
#     ConnectionError：连不上模型服务（在首次迭代时抛出）。
def stream_chat(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int | None = None,
    timeout: int = 90,
) -> Iterator[str]:
    body = _build_body(messages, model=model, temperature=temperature, max_tokens=max_tokens)

    req = urllib.request.Request(
        _endpoint(),
        data=body,
        headers=_headers(),
        method="POST",
    )

    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            detail = error.read().decode("utf-8", errors="replace")[:400]
        except Exception:
            detail = ""
        raise RuntimeError(f"模型接口返回 {error.code}（{_endpoint()}）：{detail}") from error
    except urllib.error.URLError as error:
        raise ConnectionError(f"无法连接模型服务（{_endpoint()}）：{error}") from error

    provider = _provider()
    with resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line:
                continue
            # 云端是 SSE：可能带 `data: ` 前缀，结束标记为 `[DONE]`
            if line.startswith("data:"):
                line = line[5:].strip()
                if line == "[DONE]":
                    break
            else:
                # 本地 Ollama 是纯 NDJSON，以 `done: true` 收尾
                if provider == "ollama" and '"done":true' in line.replace(" ", ""):
                    break
                if provider == "openai" and not line.startswith("{"):
                    continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if provider == "openai":
                choice = (data.get("choices") or [{}])[0] or {}
                content = (choice.get("delta") or {}).get("content") or ""
            else:
                if data.get("done"):
                    break
                content = (data.get("message") or {}).get("content") or ""
            if content:
                yield content