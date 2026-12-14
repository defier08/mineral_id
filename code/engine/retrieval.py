"""矿物资料检索与提示词组装。

职责：按提问找相关矿物文档，并把资料与规则候选压成短上下文。
矿物文档统一从 `infra.mineral_repository` 读取，避免各模块重复建缓存。
提示词刻意压短：预填充长度直接决定 Ollama 的首 token 延迟。
"""

import json
import re

from infra.mineral_repository import load_minerals
from engine.physical_filter import MatchResult
from engine.mineral_labels import (
    label_crystal_system, label_luster, label_mineral_class, label_streak,
)

# 中文问句里的高频虚词，滑动窗口会大量切出这些片段
STOP_WORDS = frozenset({
    "什么", "怎么", "如何", "为什么", "这个", "那个", "一个",
    "的是", "有什么", "是什么", "怎么区", "的特", "有啥",
    "区别", "特征", "什么区", "么区别", "有什么区",
    "the", "and", "for", "with", "what", "how", "why", "is", "are",
})

SYSTEM_PROMPT = """你是矿物学讲解助手，用通俗的简体中文回答。
【规则匹配】来自程序对用户描述的加权计算，若存在，以排名第一的候选作为首选结论；
【参考资料】只用于补充说明，不要编造数值。
先给结论，再说明依据（命中了哪些性质），最后补充 1-2 条实用鉴别要点，总共不超过 8 句话。
资料不足以判断时，直接说明还缺哪些性质。

【参考资料】
{{CONTEXT}}
"""

# 从提问里抽取检索词，不依赖分词器。
#
# 参数:
#     text: 用户提问。
# 返回:
#     去重后的关键词，最多 20 个。中文按 2/3 字滑动窗口切分，
#     再并入英文词与数字；STOP_WORDS 中的虚词被剔除。
def _extract_keywords(text: str) -> list[str]:
    characters = re.findall(r"[\u4e00-\u9fa5]", text)
    keywords: list[str] = []

    # 滑动窗口代替分词：矿物名多为 2-3 字
    keywords.extend("".join(characters[i:i + 2]) for i in range(len(characters) - 1))
    keywords.extend("".join(characters[i:i + 3]) for i in range(len(characters) - 2))
    if len(characters) <= 4:
        keywords.append("".join(characters))
    keywords.extend(re.findall(r"[a-zA-Z]{3,}", text))
    keywords.extend(re.findall(r"\d+\.?\d*", text))

    return list(dict.fromkeys(k for k in keywords if k.lower() not in STOP_WORDS))[:20]


# 检索与提问相关的矿物文档。
#
# 参数:
#     query: 用户提问；长度不足 2 时视为无检索词。
#     top_k: 模糊打分时最多返回的文档数；点名命中不受此限制。
# 返回:
#     矿物文档列表。提问里点名某矿物时直接返回所有点名命中的文档；
#     否则按加权命中分降序返回前 top_k 条。
def search_minerals(query: str, top_k: int = 3) -> list[dict]:
    if not query or len(query.strip()) < 2:
        return []

    minerals = load_minerals()
    query_lower = query.lower()

    # 直接点名矿物时短路，比模糊打分更准，也避免被 Top-K 截断挤掉
    named = [
        mineral for mineral in minerals
        if mineral.get("name_zh", "").lower() in query_lower
        or mineral.get("name_en", "").lower() in query_lower
    ]
    if named:
        return named

    keywords = _extract_keywords(query)
    if not keywords:
        return minerals[:top_k]

    scored: list[tuple[int, dict]] = []
    for mineral in minerals:
        document = json.dumps(mineral, ensure_ascii=False).lower()
        name_zh = mineral.get("name_zh", "").lower()
        name_en = mineral.get("name_en", "").lower()
        identifiers = [str(k).lower() for k in mineral.get("key_identifiers", [])]
        description = mineral.get("description_zh", "").lower()

        score = 0
        for keyword in keywords:
            word = keyword.lower()
            if word not in document:
                continue
            score += 1
            # 命中位置越关键权重越高：名称 > 鉴定特征 > 描述正文
            if word in (name_zh, name_en):
                score += 10
            elif word in name_zh or word in name_en:
                score += 5
            if any(word in item for item in identifiers):
                score += 3
            if word in description:
                score += 2
        if score > 0:
            scored.append((score, mineral))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [mineral for _, mineral in scored[:top_k]]


# 把矿物文档裁剪成前端对比卡需要的字段。
#
# 参数:
#     mineral: MongoDB 矿物文档。
# 返回:
#     只含展示字段的字典；文本字段缺值补空串，硬度允许为 null。
def to_reference(mineral: dict) -> dict:
    fields = (
        "name_zh", "name_en", "formula", "mineral_class", "crystal_system",
        "streak", "luster",
    )
    item = {name: mineral.get(name, "") for name in fields}
    # 知识卡直接展示这几个字段，库里中英混存，出口统一成中文
    item["mineral_class"] = label_mineral_class(item.get("mineral_class"))
    item["crystal_system"] = label_crystal_system(item.get("crystal_system"))
    item["streak"] = label_streak(item.get("streak"))
    item["luster"] = label_luster(item.get("luster"))
    item["hardness_min"] = mineral.get("hardness_min")
    item["hardness_max"] = mineral.get("hardness_max")
    return item


# 把检索资料与规则候选压成几行，作为 LLM 的唯一依据。
#
# 参数:
#     minerals: 检索到的矿物文档。
#     candidates: 规则匹配得到的候选列表。
# 返回:
#     紧凑的多行文本；两者都为空时返回一句兜底提示。
#     每条资料压成一行是刻意的：上下文越短，首 token 越快。
def build_context_prompt(minerals: list[dict], candidates: list[MatchResult]) -> str:
    lines: list[str] = []

    # 规则候选放最前并带物性值：LLM 需要能直接核对"用户描述 vs 候选性质"，
    # 只有得分没有数值时它会退而相信参考资料里的行
    if candidates:
        lines.append("规则匹配（按用户描述计算，排名第一为首选结论）：")
        by_name = {m.get("name_en", "").lower(): m for m in load_minerals()}
        for candidate in candidates[:3]:
            fields = "/".join(candidate.matched_fields) or "无"
            detail = by_name.get(candidate.name_en.lower())
            if detail:
                lines.append(
                    f"- {candidate.name_zh}（{candidate.name_en}）得分{candidate.score:.2f}"
                    f" · 硬度{detail.get('hardness_min', '?')}-{detail.get('hardness_max', '?')}"
                    f" · 条痕{detail.get('streak', '?')} · 光泽{detail.get('luster', '?')}"
                    f" · 命中{fields}"
                )
            else:
                lines.append(f"- {candidate.name_zh} 得分{candidate.score:.2f}，命中{fields}")

    for index, mineral in enumerate(minerals[:3], 1):
        lines.append(
            f"参考{index}. {mineral.get('name_zh', '?')}（{mineral.get('name_en', '')}）"
            f" · 硬度{mineral.get('hardness_min', '?')}-{mineral.get('hardness_max', '?')}"
            f" · 条痕{mineral.get('streak', '?')} · 光泽{mineral.get('luster', '?')}"
            f" · 晶系{mineral.get('crystal_system', '?')}"
        )

    return "\n".join(lines) if lines else "（无相关资料，请说明需要补充哪些性质）"


# 拼出交给 Ollama 的消息列表。
#
# 参数:
#     question: 本轮提问。
#     history: 最近几轮 `{role, content}`，按时间正序，可为空。
#     system_prompt: 已注入参考资料的系统提示词。
# 返回:
#     system 置顶、历史居中、本轮提问结尾的新列表。
def build_messages(question: str, history: list[dict], system_prompt: str) -> list[dict]:
    return [
        {"role": "system", "content": system_prompt},
        *[{"role": item["role"], "content": item["content"]} for item in history],
        {"role": "user", "content": question},
    ]
