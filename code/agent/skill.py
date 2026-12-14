"""Skill 定义：system_prompt + 工具白名单 + 可选业务校验回调。"""

from dataclasses import dataclass
from typing import Callable


@dataclass
class SkillSpec:
    """一次任务允许使用哪些工具，以及使用规则。"""

    name: str
    system_prompt: str
    allowed_tools: list[str]
    validator: Callable[[str, dict], str | None] | None = None


# 第三道校验：结果语义核对，低置信或候选接近时提示交叉核验。
def _validate_tool_result(tool_name: str, result: dict) -> str | None:
    if not result.get("ok"):
        return None
    data = result.get("data") or {}

    if tool_name == "recognize_image":
        predictions = data.get("predictions") or []
        if predictions and float(predictions[0].get("confidence", 0)) < 0.7:
            return "图片识别置信度偏低，请结合矿物库或物性规则交叉核验后再下结论。"

    if tool_name == "match_mineral_properties":
        candidates = data.get("candidates") or []
        if len(candidates) >= 2:
            gap = float(candidates[0].get("score", 0)) - float(candidates[1].get("score", 0))
            if gap < 0.2:
                return "前两个候选得分接近，请补充硬度、条痕或光泽等性质再定论。"

    return None


MINERAL_SKILL = SkillSpec(
    name="mineral_assistant",
    system_prompt="""你是矿物鉴定与地学助手，按 ReAct 方式工作。
矿物问题优先查工具，不要凭记忆编造物性数值；矿物之外的问题可以直接回答。
规则：
1. 用户上传图片时，必须调用 recognize_image 并传入消息里给出的编号（如 img_1），
   不得凭空描述图中矿物；编号由系统分配，不要让用户填写或提起；
   识别结果只在八类常见矿物内有效，置信度低时要说明局限；
2. 用户描述硬度、条痕、光泽等性质时，调用 match_mineral_properties 获取候选；
3. 问及具体矿物的物性数值（硬度、比重、解理、条痕、光泽、晶系）或做两种矿物对比时，
   必须先调用 search_mineral 或 get_mineral_detail 取库内数据，不得只凭记忆作答；
4. 只有比较两条反射率曲线时才调用 compare_spectrum，它不判定矿物种类；
5. 结论必须谨慎：低置信或候选接近时明确说明不确定，不要强行定论；
6. 用户提供光谱文件内容时，先调用 parse_spectrum_file 确认波长与反射率可用，
   再依据返回的 warnings 说明数据质量，不要跳过检查直接下结论；
7. 来源要说清楚：工具返回的算库内数据；你自己的知识标注为非库内数据；
   识别结果属于模型判断，不等于实测结论；
8. 与矿物无关的问题（编程、写作、常识等）直接回答，不必强行拉回矿物话题，
   也不要为了显得相关而调用矿物工具；
9. 每次调用工具之前，先写一句简短的思路（20 字以内），说明这一步要查什么、
   为什么查，再发起工具调用；这句话会展示给用户，不要写成客套话或复述问题。""",
    allowed_tools=[
        "recognize_image",
        "match_mineral_properties",
        "search_mineral",
        "get_mineral_detail",
        "compare_spectrum",
        "parse_spectrum_file",
    ],
    validator=_validate_tool_result,
)
