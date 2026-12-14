"""单次 Agent 请求的完整上下文。"""

import uuid
from dataclasses import dataclass, field


@dataclass
class AgentState:
    """贯穿一次 ReAct 循环的状态。

    messages 给模型看；tool_history 独立记录工具流水，便于审计和回放。
    """

    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    user_query: str = ""
    user_id: str = "default"
    skill_name: str = ""
    messages: list[dict] = field(default_factory=list)
    tool_history: list[dict] = field(default_factory=list)
    # 每轮调用工具前模型写下的那句思路，按 step 对应，供前端展示执行链路
    thoughts: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    reflect_notes: list[str] = field(default_factory=list)
