"""Ollama API 薄封装 — 只用标准库，不引入 SDK。

用法:
    from engine.llm_client import chat, chat_json, stream_chat
    reply = chat("什么是莫氏硬度？")
    data = chat_json("提取矿物性质", system="你是一个地质助手")
    for token in stream_chat(messages): print(token)
"""

import json
import urllib.request
import urllib.error
from typing import Iterator

OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen2.5:3b"


def _build_body(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    stream: bool = False,
    temperature: float = 0.0,
) -> bytes:
    """构造 /api/chat 的请求体。

    参数:
        messages: `[{"role": ..., "content": ...}]`，已含 system 消息。
        model: Ollama 模型名。
        stream: 是否要求 Ollama 以 NDJSON 流返回。
        temperature: 采样温度，结构化提取用 0，对话可用 0.4。
    返回:
        UTF-8 编码的 JSON 字节串。
    """
    return json.dumps({
        "model": model,
        "messages": messages,
        "stream": stream,
        "options": {"temperature": temperature},
    }).encode("utf-8")


def chat(
    prompt: str,
    system: str = "",
    model: str = DEFAULT_MODEL,
    timeout: int = 120,
    temperature: float = 0.0,
) -> str:
    """非流式提问，等待模型生成完整回复。

    参数:
        prompt: 用户提示词。
        system: 可选系统提示词，非空时作为第一条 system 消息。
        model: Ollama 模型名，默认 qwen2.5:3b。
        timeout: 请求超时秒数。
        temperature: 采样温度，默认 0 保证结果可复现。
    返回:
        模型回复文本；响应里没有 content 时返回空串。
    抛出:
        ConnectionError：连不上 Ollama 或请求超时。
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    body = _build_body(messages, model=model, stream=False, temperature=temperature)

    req = urllib.request.Request(
        OLLAMA_URL,
        data=body,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("message", {}).get("content", "")
    except urllib.error.URLError as e:
        raise ConnectionError(f"无法连接 Ollama ({OLLAMA_URL}): {e}") from e


def stream_chat(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.4,
    timeout: int = 300,
) -> Iterator[str]:
    """流式提问，逐 token 产出模型回复。

    参数:
        messages: 完整对话列表，需自行在首位放 system 消息。
        model: Ollama 模型名。
        temperature: 默认 0.4，让对话回复比结构化提取更自然。
        timeout: 连接超时秒数；长回复可放宽。
    返回:
        产出文本片段的迭代器；遇到 `done: true` 帧结束。坏帧直接跳过，
        不中断整条流。
    抛出:
        ConnectionError：连不上 Ollama（在首次迭代时抛出）。
    """
    body = _build_body(messages, model=model, stream=True, temperature=temperature)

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


def chat_json(
    prompt: str,
    system: str = "",
    model: str = DEFAULT_MODEL,
    timeout: int = 120,
    max_retries: int = 2,
    temperature: float = 0.0,
) -> dict:
    """要求模型只输出 JSON，解析失败时带着错误反馈重试。

    参数:
        prompt: 用户提示词；重试时会被替换成「上次输出有误 + 原始请求」。
        system: 业务系统提示词，函数会在末尾追加「只输出 JSON」的硬约束。
        model: Ollama 模型名。
        timeout: 单次请求超时秒数。
        max_retries: 最大重试次数，默认 2（共最多 3 次请求）。
        temperature: 默认 0.0。结构化提取必须确定性输出；实测 0.1 等低非零
            温度下 qwen2.5:3b 会明显降低「只输出 JSON」的遵从度。
    返回:
        解析后的 JSON 对象（dict）。
    抛出:
        ValueError：重试耗尽仍拿不到合法 JSON；ConnectionError 由 chat 透传。
    """
    json_system = (
        system
        + "\n\n你必须只输出一个合法的 JSON 对象，不要输出任何其他文字、解释或 markdown 代码块。"
    )

    last_error = None
    original_prompt = prompt  # 保留原始请求，重试时不能把错误提示累积进去
    for attempt in range(max_retries + 1):
        raw = chat(prompt, system=json_system, model=model, timeout=timeout, temperature=temperature)
        text = raw.strip()

        # 模型偶尔仍会用 ```json ... ``` 包裹，先剥掉再解析
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as e:
            last_error = e
            if attempt < max_retries:
                prompt = (
                    f"你上次输出不是合法 JSON（错误: {e}）。"
                    f"请重新输出，只输出纯 JSON 对象，不要 markdown 包裹。"
                    f"\n原始请求: {original_prompt}"
                )
            continue

        # 「合法但全 null」说明模型没按指令提取，等同于失败，也要重试
        if isinstance(parsed, dict) and parsed and all(v is None for v in parsed.values()):
            last_error = "模型返回了合法 JSON 但所有字段均为 null"
            if attempt < max_retries:
                prompt = (
                    f"你上次返回的 JSON 所有字段都是 null，这不符合要求。"
                    f"请认真从描述中提取真实数值后重新输出纯 JSON 对象。"
                    f"\n原始请求: {original_prompt}"
                )
            continue

        return parsed

    raise ValueError(f"LLM 未能输出有效 JSON（重试 {max_retries} 次后）: {last_error}")
