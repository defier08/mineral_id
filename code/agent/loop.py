"""通用 ReAct 循环：模型决定动作，代码负责白名单、校验和状态追踪。"""

import json
from typing import Any

from infra.llm_client import chat

from .skill import SkillSpec
from .state import AgentState
from .tools.context import session_images, session_minerals
from .tools.dispatcher import dispatch_tool
from .tools.registry import ToolRegistry


# Ollama 可能给 dict 或 JSON 字符串，统一成 dict。
def _parse_arguments(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


# Ollama 的 tool 消息可不带 id；有 id 时保留以兼容 OpenAI 风格。
def _tool_message(content: dict[str, Any], call_id: Any) -> dict[str, Any]:
    message: dict[str, Any] = {
        "role": "tool",
        "content": json.dumps(content, ensure_ascii=False),
    }
    if call_id:
        message["tool_call_id"] = call_id
    return message


# 把会话状态整理成统一返回结构，三种出口共用。
#
# minerals 取自本轮查到的矿物，供前端渲染知识卡：由工具记账得到，
# 不依赖模型在答案里复述名字，避免漏报或写错拼写。
def _result(state: AgentState, status: str, answer: str, **extra: Any) -> dict[str, Any]:
    return {
        "status": status,
        "answer": answer,
        "trace_id": state.trace_id,
        "skill": state.skill_name,
        "tool_history": state.tool_history,
        "thoughts": state.thoughts,
        "errors": state.errors,
        "reflect_notes": state.reflect_notes,
        "minerals": list(session_minerals.get()),
        **extra,
    }


# 跑完整个 ReAct 循环，直到模型不再调用工具或达到轮次上限。
#
# 每轮重算 schema：工具可能在会话中途被注册（模型造工具），
# 循环外只算一次会漏掉本轮新增的工具。
def _run_loop(
    state: AgentState,
    skill: SkillSpec,
    registry: ToolRegistry,
    max_loop: int,
) -> dict[str, Any]:
    for step in range(max_loop):
        tool_schemas = registry.to_llm_schema(skill.allowed_tools)
        response = chat(state.messages, tools=tool_schemas)
        content = str(response.get("content") or "")
        calls = response.get("tool_calls") or []

        if not calls:
            state.messages.append({"role": "assistant", "content": content})
            return _result(state, "ok", content)

        # 有工具调用时，content 是模型在动手前写的思路，不是最终答案：
        # 记进 thoughts 供前端展示「想什么 → 查什么」的链路。
        # 最后一轮没有 tool_calls 的 content 是答案本身，不能记成思考。
        if content.strip():
            state.thoughts.append({"step": step, "text": content.strip()})

        state.messages.append(response.get("message") or {
            "role": "assistant",
            "content": content,
            "tool_calls": calls,
        })

        for call in calls:
            function = call.get("function") or {}
            name = str(function.get("name") or "")
            raw_args = _parse_arguments(function.get("arguments"))
            call_id = call.get("id")

            if name not in skill.allowed_tools:
                error = f"工具 {name} 未被当前 Skill 允许"
                state.errors.append(error)
                state.messages.append(_tool_message({"ok": False, "error": error}, call_id))
                continue

            tool = registry.get(name)
            if tool and tool.risk_level == "high":
                state.messages.append(_tool_message({"status": "pending_confirm"}, call_id))
                return _result(
                    state, "need_confirm", "",
                    pending_tool=name, pending_args=raw_args,
                )

            result = dispatch_tool(registry, name, raw_args)
            state.tool_history.append({
                "step": step,
                "trace_id": state.trace_id,
                "tool": name,
                "args": raw_args,
                "ok": result["ok"],
            })
            state.messages.append(_tool_message(result, call_id))

            note = (
                skill.validator(name, result, state.user_query)
                if skill.validator
                else None
            )
            if note:
                # 卡片上显示陈述句，模型收到的是指令句，两者不能混用
                state.reflect_notes.append(note.for_user)
                state.messages.append({"role": "system", "content": f"反思提示：{note.for_model}"})

    return _result(state, "max_loop", "达到最大轮次仍未得出结论")


# 执行一轮 ReAct 会话，返回答案与可审计的流水。
#
# 参数:
#     history: 之前的对话，按时间正序，不含本轮提问；
#         放在规则说明之后、本轮提问之前，模型才能理解“我刚才问过什么”。
#     images: 本次上传的图片，按顺序登记成 img_1、img_2 供模型按编号引用。
#
# 图片不再由代码强制前置识别：模型拿得到编号，要不要识别、识别哪张由它决定。
# 真正的字节放在 session_images 里按请求隔离，既进不了对话也不占上下文。
def run_agent(
    query: str,
    skill: SkillSpec,
    registry: ToolRegistry,
    user_id: str = "default",
    max_loop: int = 5,
    history: list[dict[str, Any]] | None = None,
    images: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    image_store = {
        f"img_{index}": image
        for index, image in enumerate(images or [], start=1)
    }

    text = query
    if image_store:
        ids = "、".join(image_store)
        text += (
            f"\n[用户本次上传了 {len(image_store)} 张图片，编号：{ids}。"
            "需要识别时调用 recognize_image 并传入对应编号，不要凭空描述图中内容。]"
        )

    state = AgentState(user_query=query, user_id=user_id, skill_name=skill.name)
    state.messages = [
        {"role": "system", "content": skill.system_prompt},
        # 只保留 user/assistant 两个角色，工具消息和空内容不进历史
        *[
            {"role": item["role"], "content": str(item.get("content", ""))}
            for item in (history or [])
            if item.get("role") in {"user", "assistant"} and str(item.get("content", "")).strip()
        ],
        {"role": "user", "content": text},
    ]

    token = session_images.set(image_store)
    # 显式置空：上一轮的命中矿物不能混进这一轮的知识卡
    mineral_token = session_minerals.set([])
    try:
        return _run_loop(state, skill, registry, max_loop)
    finally:
        session_minerals.reset(mineral_token)
        session_images.reset(token)