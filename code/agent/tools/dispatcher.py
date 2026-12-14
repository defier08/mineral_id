"""工具分发：结构校验 → 执行 → 统一异常包装。"""

from typing import Any

from pydantic import ValidationError

from .registry import ToolRegistry


# 把 Pydantic 错误转成可 JSON 序列化的字段级列表。
def _validation_errors(error: ValidationError) -> list[dict[str, Any]]:
    return [
        {
            "loc": list(item.get("loc", ())),
            "msg": item.get("msg", ""),
            "type": item.get("type", ""),
        }
        for item in error.errors(include_url=False)
    ]


# 执行单个工具，三类失败分开返回，便于模型针对性重试。
def dispatch_tool(
    registry: ToolRegistry,
    name: str,
    raw_args: dict[str, Any],
) -> dict[str, Any]:
    tool = registry.get(name)
    if tool is None:
        return {
            "ok": False,
            "error_type": "tool_not_found",
            "message": f"工具 {name} 不存在，请从可用工具中选择",
        }

    try:
        args = tool.args_model(**raw_args)
    except ValidationError as error:
        return {
            "ok": False,
            "error_type": "invalid_args",
            "message": _validation_errors(error),
        }

    try:
        result = tool.func(**args.model_dump())
    except Exception as error:  # noqa: BLE001 - 工具异常必须回填给模型
        return {
            "ok": False,
            "error_type": "execution_error",
            "message": str(error),
        }

    return {"ok": True, "data": result}
