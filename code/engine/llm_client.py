"""Ollama API 薄封装 — 标准库，零外部依赖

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

OLLAMA_URL = "http://localhost:11434/api/chat"   # Ollama 本地服务地址
DEFAULT_MODEL = "qwen2.5:3b"                      # 默认模型（通义千问 2.5 3B）


def _build_body(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    stream: bool = False,
    temperature: float = 0.0,
) -> bytes:
    return json.dumps({
        "model": model,                # 模型名
        "messages": messages,          # 消息列表
        "stream": stream,              # 是否流式返回
        "options": {"temperature": temperature},  # 采样温度
    }).encode("utf-8")


def chat(
    prompt: str,
    system: str = "",
    model: str = DEFAULT_MODEL,
    timeout: int = 120,
    temperature: float = 0.0,
) -> str:
    """发送 prompt，返回模型文本回复"""
    messages = []                      # 构造消息列表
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
            data = json.loads(resp.read().decode("utf-8"))   # Ollama 响应 JSON
            return data.get("message", {}).get("content", "")  # 提取回复文本
    except urllib.error.URLError as e:
        raise ConnectionError(f"无法连接 Ollama ({OLLAMA_URL}): {e}") from e


def stream_chat(
    messages: list[dict],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.4,
    timeout: int = 300,
) -> Iterator[str]:
    """流式调用 Ollama，逐 token 返回内容字符串

    messages: [{"role": "system|user|assistant", "content": "..."}]
    """
    body = _build_body(messages, model=model, stream=True, temperature=temperature)

    req = urllib.request.Request(
        OLLAMA_URL,
        data=body,
        headers={"Content-Type": "application/json"},
    )

    try:
        resp = urllib.request.urlopen(req, timeout=timeout)   # 流式响应对象
    except urllib.error.URLError as e:
        raise ConnectionError(f"无法连接 Ollama ({OLLAMA_URL}): {e}") from e

    with resp:
        for raw_line in resp:                # 逐行读取 NDJSON 流
            if not raw_line:
                continue
            try:
                data = json.loads(raw_line.decode("utf-8"))
            except json.JSONDecodeError:
                continue
            if data.get("done"):              # 最后一帧 done=True
                break
            content = data.get("message", {}).get("content", "")
            if content:
                yield content                 # 逐 token 产出


def chat_json(
    prompt: str,
    system: str = "",
    model: str = DEFAULT_MODEL,
    timeout: int = 120,
    max_retries: int = 2,
    temperature: float = 0.0,
) -> dict:
    """发送 prompt，要求返回 JSON。解析失败自动重试。

    temperature 默认 0.0：结构化提取需要确定性输出；使用 0.1 等低非零温度时，
    qwen2.5:3b 在部分运行环境下对“只输出 JSON”指令遵从度会明显下降（返回全 null）。
    """
    json_system = (                           # 强制 JSON 输出的系统提示
        system
        + "\n\n你必须只输出一个合法的 JSON 对象，不要输出任何其他文字、解释或 markdown 代码块。"
    )

    last_error = None                         # 最近一次 JSON 解析错误
    original_prompt = prompt                  # 保存原始请求，避免重试时覆盖
    for attempt in range(max_retries + 1):    # 重试循环
        raw = chat(prompt, system=json_system, model=model, timeout=timeout, temperature=temperature)
        text = raw.strip()

        # 去除可能的 markdown 代码块包裹
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as e:
            last_error = e
            if attempt < max_retries:
                # 构造重试 prompt，提示上次错误
                prompt = (
                    f"你上次输出不是合法 JSON（错误: {e}）。"
                    f"请重新输出，只输出纯 JSON 对象，不要 markdown 包裹。"
                    f"\n原始请求: {original_prompt}"
                )
            continue

        # 模型可能返回“合法但全 null”的 JSON（指令未遵从），视为失败并重试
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
