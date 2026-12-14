"""工具注册表：本地工具与远程工具统一入口。"""

from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel


@dataclass
class ToolDef:
    """单个工具的描述与执行入口。"""

    name: str
    func: Callable[..., Any]
    args_model: type[BaseModel]
    description: str
    risk_level: str = "low"  # low / high；高危工具需要人工确认
    source: str = "local"    # local / mcp


class ToolRegistry:
    """进程内工具表；新增工具只注册，不改分发代码。"""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDef] = {}

    def register(self, tool: ToolDef) -> None:
        if tool.risk_level not in {"low", "high"}:
            raise ValueError(f"未知风险级别: {tool.risk_level}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDef | None:
        return self._tools.get(name)

    # 只导出白名单工具的 schema，避免把全部工具喂给模型。
    def to_llm_schema(self, names: list[str]) -> list[dict[str, Any]]:
        schemas: list[dict[str, Any]] = []
        for name in names:
            tool = self._tools.get(name)
            if tool is None:
                continue
            schemas.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.args_model.model_json_schema(),
                },
            })
        return schemas

    def all_names(self) -> list[str]:
        return list(self._tools.keys())
