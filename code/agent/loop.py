"""通用 ReAct 循环：模型决定动作，代码负责白名单、校验和状态追踪。"""

import json
import re
from typing import Any

from infra.llm_client import chat

from .skill import SkillSpec
from .state import AgentState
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


# 判断当前提问是否需要矿物工具；对话回顾和普通闲聊不需要。
#
# 参数:
#     query: 当前用户提问。
# 返回:
#     明确涉及矿物鉴定、图片或光谱时返回 True。
def _needs_tools(query: str) -> bool:
    return bool(re.search(
        r"矿物|矿石|岩石|石英|方解石|硬度|条痕|光泽|晶系|比重|密度|颜色|解理|断口|"
        r"莫氏|薄片|化学式|鉴定|图片|照片|识别|光谱|反射率|"
        r"mineral|quartz|calcite|spectrum|cleavage|luster",
        query,
        re.IGNORECASE,
    ))


# 执行一轮 ReAct 会话，返回答案与可审计的流水。
#
# 参数:
#     history: 之前的对话，按时间正序，不含本轮提问；
#         放在规则说明之后、本轮提问之前，模型才能理解“我刚才问过什么”。
def run_agent(
    query: str,
    skill: SkillSpec,
    registry: ToolRegistry,
    user_id: str = "default",
    max_loop: int = 5,
    history: list[dict[str, Any]] | None = None,
    images: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    state = AgentState(user_query=query, user_id=user_id, skill_name=skill.name)
    state.messages = [
        {"role": "system", "content": skill.system_prompt},
        # 只保留 user/assistant 两个角色，工具消息和空内容不进历史
        *[
            {"role": item["role"], "content": str(item.get("content", ""))}
            for item in (history or [])
            if item.get("role") in {"user", "assistant"} and str(item.get("content", "")).strip()
        ],
        {
            "role": "user",
            "content": query + (f"\n[用户本次上传了 {len(images or [])} 张图片。]" if images else ""),
        },
    ]
    # 无关闲聊或回顾本次对话不需要工具。实测 qwen3:14b 同时收到五个工具
    # schema 时会偶尔忽略历史，误答“无法查看之前的对话”；这类问题直接对话。
    if images or _needs_tools(query):
        tool_schemas = registry.to_llm_schema(skill.allowed_tools)
    else:
        tool_schemas = []

    # 图片先进入识别工具，模型只接收标签和置信度，不把大段 base64 放进对话。
    # 模型之后仍可继续调用矿物库工具交叉核对。
    pending_images = list(images or [])

    for step in range(max_loop):
        # 模型第一次做决策前，先把本次附件的真实识别结果放进流水。
        # 每张图单独调用，避免只识别第一张而漏掉其余附件。
        while pending_images:
            image = pending_images.pop(0)
            data = str(image.get("data") or "")
            args = {"image": data} if data else {}
            result = dispatch_tool(registry, "recognize_image", args)
            # 审计记录不保存 base64，防止响应体和日志被图片内容撑大
            audit_args = {"filename": image.get("name", ""), "has_data": bool(data)}
            state.tool_history.append({
                "step": step,
                "trace_id": state.trace_id,
                "tool": "recognize_image",
                "args": audit_args,
                "ok": result["ok"],
            })
            state.messages.append(_tool_message(result, None))
            note = skill.validator("recognize_image", result) if skill.validator else None
            if note:
                state.reflect_notes.append(note)
                state.messages.append({"role": "system", "content": f"反思提示：{note}"})

        response = chat(state.messages, tools=tool_schemas)
        content = str(response.get("content") or "")
        calls = response.get("tool_calls") or []

        if not calls:
            state.messages.append({"role": "assistant", "content": content})
            return {
                "status": "ok",
                "answer": content,
                "trace_id": state.trace_id,
                "skill": state.skill_name,
                "tool_history": state.tool_history,
                "errors": state.errors,
                "reflect_notes": state.reflect_notes,
            }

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
                return {
                    "status": "need_confirm",
                    "answer": "",
                    "trace_id": state.trace_id,
                    "skill": state.skill_name,
                    "tool_history": state.tool_history,
                    "errors": state.errors,
                    "reflect_notes": state.reflect_notes,
                    "pending_tool": name,
                    "pending_args": raw_args,
                }

            result = dispatch_tool(registry, name, raw_args)
            state.tool_history.append({
                "step": step,
                "trace_id": state.trace_id,
                "tool": name,
                "args": raw_args,
                "ok": result["ok"],
            })
            state.messages.append(_tool_message(result, call_id))

            note = skill.validator(name, result) if skill.validator else None
            if note:
                state.reflect_notes.append(note)
                state.messages.append({"role": "system", "content": f"反思提示：{note}"})

    return {
        "status": "max_loop",
        "answer": "达到最大轮次仍未得出结论",
        "trace_id": state.trace_id,
        "skill": state.skill_name,
        "tool_history": state.tool_history,
        "errors": state.errors,
        "reflect_notes": state.reflect_notes,
    }
