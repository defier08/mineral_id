"""ReAct 智能体会话编排：装配工具表并运行通用 Agent 内核。"""

from agent.loop import run_agent
from agent.skill import MINERAL_SKILL
from agent.tools import implementations as impl
from agent.tools.registry import ToolDef, ToolRegistry
from agent.tools.schemas import (
    CompareSpectrumArgs,
    GetMineralDetailArgs,
    MatchPropertiesArgs,
    ParseSpectrumArgs,
    RecognizeImageArgs,
    SearchMineralArgs,
)

_registry: ToolRegistry | None = None


def build_registry() -> ToolRegistry:
    """启动时一次性注册 Agent 可用工具。"""
    registry = ToolRegistry()
    registry.register(ToolDef(
        "recognize_image",
        impl.recognize_image,
        RecognizeImageArgs,
        "识别用户上传图片的矿物类别，返回标签与置信度",
    ))
    registry.register(ToolDef(
        "match_mineral_properties",
        impl.match_mineral_properties,
        MatchPropertiesArgs,
        "从用户描述的硬度、条痕、光泽等性质匹配候选矿物",
    ))
    registry.register(ToolDef(
        "search_mineral",
        impl.search_mineral,
        SearchMineralArgs,
        "按关键词检索矿物库，返回资料摘要；返回 not_found 表示库内确实没有该矿物，不要换词重试",
    ))
    registry.register(ToolDef(
        "get_mineral_detail",
        impl.get_mineral_detail,
        GetMineralDetailArgs,
        "按英文名查询矿物完整物性与描述",
    ))
    registry.register(ToolDef(
        "compare_spectrum",
        impl.compare_spectrum,
        CompareSpectrumArgs,
        "计算两条反射率曲线的皮尔逊相关系数，不判定矿物种类",
    ))
    registry.register(ToolDef(
        "parse_spectrum_file",
        impl.parse_spectrum_file,
        ParseSpectrumArgs,
        "解析光谱文件文本，检查波长与反射率是否可用，返回摘要",
    ))
    return registry


def get_registry() -> ToolRegistry:
    """进程内复用工具表，避免每次请求重建。"""
    global _registry
    if _registry is None:
        _registry = build_registry()
    return _registry


def agent_chat(
    query: str,
    user_id: str = "default",
    history: list[dict] | None = None,
    images: list[dict] | None = None,
) -> dict:
    """运行一次 ReAct 会话；history 是之前的对话，images 是本次图片附件。"""
    return run_agent(
        query, MINERAL_SKILL, get_registry(),
        user_id=user_id, history=history, images=images,
    )
