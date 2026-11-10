"""聊天服务 — 基于本地矿物知识库的 RAG 检索与提示词组装。

只做三件事：检索相关矿物、把结果格式化成上下文、把请求消息转成 Ollama
格式。SSE 流式传输与 HTTP 边界由路由层负责，本模块不碰 Response 对象。
"""

import json
import re

from db.connection import get_collection

# 中文问句里的高频虚词，滑动窗口会大量切出这些片段，先剔除再检索
STOP_WORDS = frozenset({
    "什么", "怎么", "如何", "为什么", "这个", "那个", "一个",
    "的是", "有什么", "是什么", "怎么区", "的特", "有啥",
    "区别", "特征", "什么区", "么区别", "有什么区",
    "the", "and", "for", "with", "what", "how", "why", "is", "are",
})

MINERAL_EXPERT_SYSTEM = """你是一位矿物学专家助手，帮用户鉴定矿物、解释矿物学概念、回答物理性质问题。

回答风格:
1. 口语化中文，像博物馆讲解员跟参观者聊天
2. 专业术语附一句简短解释（如"解理 — 矿物受力后沿特定方向裂开成平面的性质"）
3. 不知道就说不知道，不编造数据；长度适中，可用短段落和分点
4. 先说明推理依据（引用下面给出的具体性质数据），再给结论
5. 如果用户描述了一块矿物的特征，可引导他们去「识别工作台」做精确匹配

常识参考:
- 莫氏硬度 1-10：滑石1 石膏2 方解石3 萤石4 磷灰石5 正长石6 石英7 黄玉8 刚玉9 金刚石10
- 指甲 ≈ 2.5，铜币 ≈ 3.5，小刀 ≈ 5.5，玻璃 ≈ 6
- 常见光泽：vitreous(玻璃) metallic(金属) pearly(珍珠) greasy(油脂) dull(土状) resinous(树脂)
- 常见晶系：triclinic monoclinic orthorhombic trigonal hexagonal tetragonal isometric
- 常见造岩矿物：石英、长石、云母、辉石、角闪石、橄榄石、方解石

【数据库参考资料】
{{CONTEXT}}
"""


def _extract_keywords(text: str) -> list[str]:
    """从提问里抽取检索词，不依赖分词器。

    参数:
        text: 用户最新一条提问。
    返回:
        去重后的关键词列表，最多 20 个。中文按 2/3 字滑动窗口切分，
        再并入连续英文词与数字；STOP_WORDS 中的虚词被剔除。
    """
    characters = re.findall(r"[\u4e00-\u9fa5]", text)
    keywords: list[str] = []

    # 滑动窗口代替分词：矿物名多为 2-3 字，窗口能覆盖「方解石」「石英」这类词
    keywords.extend("".join(characters[i:i + 2]) for i in range(len(characters) - 1))
    keywords.extend("".join(characters[i:i + 3]) for i in range(len(characters) - 2))
    if len(characters) <= 4:
        keywords.append("".join(characters))

    keywords.extend(re.findall(r"[a-zA-Z]{3,}", text))
    keywords.extend(re.findall(r"\d+\.?\d*", text))

    unique = list(dict.fromkeys(k for k in keywords if k.lower() not in STOP_WORDS))
    return unique[:20]


def search_minerals(query: str, top_k: int = 5) -> list[dict]:
    """检索与提问相关的矿物文档，按关键词命中程度排序。

    参数:
        query: 用户提问文本；长度不足 2 时视为无检索词。
        top_k: 最多返回的文档数。
    返回:
        矿物文档字典列表（已去掉 `_id`）。提问里直接点名某矿物时，
        优先返回所有点名命中的文档；否则按加权命中分降序返回前 top_k 条。
    """
    if not query or len(query.strip()) < 2:
        return []

    minerals = list(get_collection("minerals").find({}, {"_id": 0}))
    query_lower = query.lower()

    # 直接点名矿物时短路：比模糊打分更准，也避免 Top-K 截断把该矿物挤掉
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


def build_context_prompt(minerals: list[dict]) -> str:
    """把检索到的矿物资料格式化成注入 system prompt 的文本。

    参数:
        minerals: 检索到的矿物文档列表，可为空。
    返回:
        每条矿物一段、字段逐行列出的中文文本；空列表时返回一句提示，
        让模型改为基于通用矿物学知识回答。
    """
    if not minerals:
        return "（未检索到相关矿物资料，请基于通用矿物学知识回答）"

    lines: list[str] = []
    for index, mineral in enumerate(minerals, 1):
        lines.append(f"【矿物 {index}】{mineral.get('name_zh', '未知')}（{mineral.get('name_en', 'unknown')}）")
        lines.append(f"  化学式：{mineral.get('formula', '')}")
        lines.append(f"  分类：{mineral.get('mineral_class', '')} · 晶系：{mineral.get('crystal_system', '')}")
        lines.append(f"  硬度：{mineral.get('hardness_min', '')}-{mineral.get('hardness_max', '')} "
                     f"· 比重：{mineral.get('specific_gravity_min', '')}-{mineral.get('specific_gravity_max', '')}")
        lines.append(f"  条痕：{mineral.get('streak', '')} · 光泽：{mineral.get('luster', '')}")

        # 可选字段只在有值时输出，避免给模型塞一堆「None」
        optional_fields = (
            ("解理", mineral.get("cleavage")),
            ("断口", mineral.get("fracture")),
            ("典型颜色", ", ".join(mineral.get("color_typical", []))),
            ("晶习", ", ".join(mineral.get("crystal_habit", []))),
            ("关键鉴定特征", "；".join(mineral.get("key_identifiers", []))),
        )
        for label, value in optional_fields:
            if value:
                lines.append(f"  {label}：{value}")

        description = mineral.get("description_zh", "")
        if description:
            # 描述可能很长，截断以控制注入的上下文长度
            excerpt = description[:150] + "..." if len(description) > 150 else description
            lines.append(f"  描述：{excerpt}")
        lines.append("")

    return "\n".join(lines)


def build_ollama_messages(messages: list[dict], system_prompt: str) -> list[dict]:
    """把 API 消息列表转成 Ollama 需要的消息结构。

    参数:
        messages: `[{"role": "user|assistant", "content": "..."}]`，按时间正序。
        system_prompt: 已注入检索上下文的系统提示词。
    返回:
        以单条 system 消息开头、后接原对话的新列表；不修改传入的列表。
    """
    conversation = [
        {"role": message["role"], "content": message["content"]}
        for message in messages
    ]
    return [{"role": "system", "content": system_prompt}, *conversation]
