"""聊天服务 — 多轮流式对话（SSE）封装 Ollama，支持数据库检索（RAG）"""

import json
import re
from typing import Iterator, Optional

from engine.llm_client import stream_chat as ollama_stream
from db.connection import get_collection

# 矿物学专家 system prompt — 带 RAG 上下文 + 视觉通道
MINERAL_EXPERT_SYSTEM = """你是一位矿物学专家助手，专长是帮用户鉴定矿物、解释矿物学概念、回答关于矿物物理性质的问题。

回答风格要求:
1. 用口语化中文，像博物馆讲解员在跟参观者聊天
2. 涉及专业术语时附上简短解释（如"解理 — 矿物受力后沿特定方向裂开成平面的性质"）
3. 如果用户描述了一块矿物的特征，可以引导他们去工作台用物理性质模式或自然语言模式做精确匹配
4. 不知道就说不知道，不要编造数据
5. 长度适中，避免长篇大论；可以用短段落和分点

【重要】回答要有推理过程：
- 先说明你是如何从数据库资料中得出结论的
- 引用具体的矿物性质数据作为依据
- 如果有多种可能，比较它们的异同点
- 用"推理过程："开头，然后给出结论

【视觉通道说明】（如果上下文中有"视觉通道分析结果"）：
- 系统会用 CLIP 视觉模型对用户上传的图片做相似度排序
- **重要**：排序结果仅基于数据库中的有限矿物，数据库可能不全！
- 你要：
  1. 描述图片的视觉特征（颜色、光泽、透明度、晶体形态、断口等）
  2. 基于视觉特征，给出**更广泛**的矿物学分析，而不仅限于数据库候选
  3. 对于视觉排序中的候选，结合用户描述的物理性质判断匹配度
  4. 如果视觉特征指向数据库之外的矿物，应指出并建议查阅专业资料
- 视觉相似度是相对值：
  - ≥0.25：较强匹配
  - 0.20-0.25：弱匹配
  - <0.20：仅供参考
- **不要**只看视觉排序结果就下结论，要综合分析

你可以参考的常识:
- 莫氏硬度 1-10：滑石1 石膏2 方解石3 萤石4 磷灰石5 正长石6 石英7 黄玉8 刚玉9 金刚石10
- 指甲 ≈ 2.5，铜币 ≈ 3.5，小刀 ≈ 5.5，玻璃 ≈ 6
- 常见光泽：vitreous(玻璃) metallic(金属) pearly(珍珠) greasy(油脂) dull(土状) resinous(树脂) adamantine(金刚)
- 常见晶系：triclinic monoclinic orthorhombic trigonal hexagonal tetragonal isometric
- 常见造岩矿物：石英、长石（钾长石、斜长石）、云母、辉石、角闪石、橄榄石、方解石
- 常见矿石矿物：黄铁矿、黄铜矿、磁铁矿、赤铁矿、方铅矿、闪锌矿

【数据库参考资料】
以下是从矿物数据库中检索到的相关矿物资料，请参考但不局限于这些数据：
{{CONTEXT}}
"""


def search_minerals(query: str, top_k: int = 5) -> list[dict]:
    """从 MongoDB 矿物库中检索与查询相关的矿物

    使用关键词匹配：名称、描述、关键鉴定特征、颜色等
    """
    # 边界处理：空查询或过短
    if not query or len(query.strip()) < 2:
        return []

    coll = get_collection("minerals")   # MongoDB minerals 集合

    # 获取数据库中所有矿物名称（用于精确匹配）
    all_docs = list(coll.find({}, {"_id": 0}))
    if not all_docs:
        return []

    # 检查用户查询中提到了哪些矿物名称
    mentioned_minerals = []
    query_lower = query.lower()
    for doc in all_docs:
        name_zh = doc.get("name_zh", "").lower()
        name_en = doc.get("name_en", "").lower()
        # 如果查询中包含矿物名称，记录下来
        if name_zh and name_zh in query_lower:
            mentioned_minerals.append(doc)
        elif name_en and name_en.lower() in query_lower:
            mentioned_minerals.append(doc)

    # 如果用户明确提到了矿物名称，只返回这些矿物
    if mentioned_minerals:
        return mentioned_minerals

    # 边界处理：top_k 范围
    top_k = max(1, min(50, top_k))

    # 提取关键词（中文词、英文词、数字）
    keywords = _extract_keywords(query)
    if not keywords:
        # 没有提取到关键词，返回前 top_k 个作为默认
        return all_docs[:top_k]

    # 打分排序
    scored = []                          # (得分, 文档) 元组列表
    for doc in all_docs:
        score = 0                        # 当前文档累计得分
        doc_str = json.dumps(doc, ensure_ascii=False).lower()  # 文档全文（用于关键词包含匹配）

        name_zh = doc.get("name_zh", "").lower()   # 中文名小写
        name_en = doc.get("name_en", "").lower()   # 英文名小写

        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in doc_str:
                # 关键词出现在文档中，基础分
                score += 1

                # 名称完全匹配加分最多
                if kw_lower == name_zh or kw_lower == name_en:
                    score += 10
                # 名称包含加分
                elif kw_lower in name_zh or kw_lower in name_en:
                    score += 5
                # 关键鉴定特征匹配加分
                key_ids = [k.lower() for k in doc.get("key_identifiers", [])]
                if any(kw_lower in k for k in key_ids):
                    score += 3
                # 描述匹配加分
                desc = doc.get("description_zh", "").lower()
                if kw_lower in desc:
                    score += 2

        # 只有得分 > 0 的才返回（至少有一个匹配）
        if score > 0:
            scored.append((score, doc))

    scored.sort(key=lambda x: x[0], reverse=True)   # 按得分降序
    return [doc for _, doc in scored[:top_k]]


def _extract_keywords(text: str) -> list[str]:
    """从用户输入中提取检索关键词"""
    keywords = []                        # 关键词列表

    # 中文处理：提取所有 2 字和 3 字的中文词片段
    # 因为没有分词器，用滑动窗口方式提取
    cn_chars = re.findall(r'[\u4e00-\u9fa5]', text)   # 中文字符列表
    if len(cn_chars) >= 2:
        # 提取所有 2 字词
        for i in range(len(cn_chars) - 1):
            keywords.append(''.join(cn_chars[i:i+2]))
        # 提取所有 3 字词
        for i in range(len(cn_chars) - 2):
            keywords.append(''.join(cn_chars[i:i+3]))
        # 如果只有 2-3 个字，也保留完整的
        if len(cn_chars) <= 4:
            keywords.append(''.join(cn_chars))

    # 提取英文词
    en_words = re.findall(r'[a-zA-Z]{3,}', text)
    keywords.extend(en_words)

    # 提取数字（硬度值等）
    numbers = re.findall(r'\d+\.?\d*', text)
    keywords.extend(numbers)

    # 过滤掉常见停用词
    stop_words = {"什么", "怎么", "如何", "为什么", "这个", "那个", "一个",
                  "的是", "有什么", "是什么", "怎么区", "的特", "有啥",
                  "the", "and", "for", "with", "what", "how", "why", "is", "are",
                  "区别", "特征", "什么区", "么区别", "有什么区"}
    keywords = [k for k in keywords if k.lower() not in stop_words]

    # 去重，保持顺序
    seen = set()                         # 已见关键词集合
    unique = []                          # 去重后的关键词列表
    for k in keywords:
        if k not in seen:
            seen.add(k)
            unique.append(k)

    return unique[:20]  # 最多20个关键词


def build_context_prompt(minerals: list[dict]) -> str:
    """将检索到的矿物数据格式化为上下文文本"""
    if not minerals:
        return "（未检索到相关矿物资料，请基于通用矿物学知识回答）"

    lines = []                           # 上下文文本行列表
    for i, m in enumerate(minerals, 1):
        name_zh = m.get("name_zh", "未知")
        name_en = m.get("name_en", "unknown")
        formula = m.get("formula", "")
        mineral_class = m.get("mineral_class", "")
        crystal_system = m.get("crystal_system", "")
        h_min = m.get("hardness_min", "")
        h_max = m.get("hardness_max", "")
        sg_min = m.get("specific_gravity_min", "")
        sg_max = m.get("specific_gravity_max", "")
        streak = m.get("streak", "")
        luster = m.get("luster", "")
        cleavage = m.get("cleavage", "")
        fracture = m.get("fracture", "")
        description = m.get("description_zh", "")
        key_ids = m.get("key_identifiers", [])
        colors = m.get("color_typical", [])
        habits = m.get("crystal_habit", [])

        lines.append(f"【矿物 {i}】{name_zh}（{name_en}）")
        lines.append(f"  化学式：{formula}")
        lines.append(f"  分类：{mineral_class} · 晶系：{crystal_system}")
        lines.append(f"  硬度：{h_min}-{h_max} · 比重：{sg_min}-{sg_max}")
        lines.append(f"  条痕：{streak} · 光泽：{luster}")
        if cleavage:
            lines.append(f"  解理：{cleavage}")
        if fracture:
            lines.append(f"  断口：{fracture}")
        if colors:
            lines.append(f"  典型颜色：{', '.join(colors)}")
        if habits:
            lines.append(f"  晶习：{', '.join(habits)}")
        if key_ids:
            lines.append(f"  关键鉴定特征：{'；'.join(key_ids)}")
        if description:
            lines.append(f"  描述：{description[:150]}..." if len(description) > 150 else f"  描述：{description}")
        lines.append("")

    return "\n".join(lines)


def build_ollama_messages(req_messages: list[dict], system_prompt: str) -> list[dict]:
    """将 API 请求消息转换为 Ollama 格式（图片不传给 LLM，由视觉通道处理）"""
    messages = [{"role": "system", "content": system_prompt}]   # 系统消息

    for m in req_messages:
        if m["role"] not in ("user", "assistant"):
            continue

        # 纯文本内容 — 视觉分析结果已注入 system prompt
        content = m.get("content", "")
        if m.get("image") and m["role"] == "user":
            # 用户消息如果只有图片没文字，补一句说明
            if not content.strip():
                content = "（用户上传了一张矿物图片，请根据视觉分析结果回答）"

        messages.append({"role": m["role"], "content": content})

    return messages


def run_vision_channel(image_base64: str, top_k: int = 5) -> dict:
    """视觉通道 — 用 CLIP 对图片做零样本矿物排序

    返回:
        {
            "success": bool,
            "ranked": [{"name_zh", "name_en", "score"}, ...],
            "context_text": str,   # 可注入 system prompt 的文本
            "error": str | None,
        }
    """
    try:
        from engine.vision_ranker import rank_minerals
        from db.connection import get_collection
    except ImportError as e:
        return {"success": False, "ranked": [], "context_text": "", "error": f"视觉模块不可用: {e}"}

    try:
        coll = get_collection("minerals")
        all_minerals = list(coll.find({}, {"_id": 0}))   # 全量矿物数据
        if not all_minerals:
            return {"success": False, "ranked": [], "context_text": "", "error": "矿物数据库为空"}

        # 去掉 base64 头部（如 "data:image/png;base64,..."）
        img_b64 = image_base64
        if "," in img_b64:
            img_b64 = img_b64.split(",", 1)[1]

        ranked = rank_minerals(img_b64, all_minerals)    # CLIP 排序结果

        # 取 Top-K
        top = ranked[:top_k]                             # 前 K 个候选

        # 构造上下文文本（注入 system prompt）
        lines = ["【视觉通道分析结果（CLIP 零样本排序）】"]
        lines.append(f"对用户上传图片做了视觉相似度排序，从数据库中的 {len(all_minerals)} 种矿物中筛选：")
        lines.append("")
        for i, r in enumerate(top, 1):
            lines.append(
                f"  {i}. {r.name_zh}（{r.name_en}）相似度={r.score:.4f}"
            )
        lines.append("")
        lines.append("⚠️ **重要提示**：")
        lines.append(f"- 以上结果仅基于本系统数据库中的 {len(all_minerals)} 种矿物候选池")
        lines.append("- 数据库可能不全，相似度最高的矿物不一定就是正确答案")
        lines.append("- 请结合用户描述的物理性质（硬度、条痕、光泽等）综合判断")
        lines.append("- 如果用户描述的特征与视觉排序结果冲突，应指出冲突并建议进一步测试")
        lines.append("- 对于不在数据库中的矿物，请描述其视觉特征并建议用户查阅专业资料")
        lines.append("")

        return {
            "success": True,
            "ranked": [
                {"name_zh": r.name_zh, "name_en": r.name_en, "score": round(r.score, 4)}
                for r in top
            ],
            "context_text": "\n".join(lines),
            "error": None,
        }

    except Exception as e:  # noqa: BLE001
        return {"success": False, "ranked": [], "context_text": "", "error": f"视觉分析失败: {e}"}


# stream_chat 复用 engine.llm_client.stream_chat，见顶部 import
