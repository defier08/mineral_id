"""原子工具实现：复用现有能力，不引入新模型或新数据来源。"""

import base64
import binascii

from api.services.retrieval_service import search_minerals, to_reference
from engine.identification import answer
from engine.image_recognition import recognize
from engine.mineral_repository import load_minerals


# 调用现有图片识别 HTTP 适配器。
def recognize_image(image: str) -> dict:
    raw = image.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as error:
        return {"error": f"图片解码失败: {error}"}

    result = recognize([data])
    return {
        "available": result.available,
        "message": result.message,
        "predictions": [
            {"label": item.label, "confidence": item.confidence}
            for item in result.predictions
        ],
    }


# 按关键词从矿物库检索资料摘要。
def search_mineral(query: str, top_k: int = 3) -> dict:
    docs = search_minerals(query, top_k=top_k)
    return {"items": [to_reference(doc) for doc in docs]}


# 复用规则引擎，从自然语言里抽性质并打分。
def match_mineral_properties(question: str, top_k: int = 3) -> dict:
    result = answer(question, top_k=top_k)
    return {
        "extracted": result.extracted,
        "summary": result.summary,
        "candidates": [
            {
                "name_zh": item.name_zh,
                "name_en": item.name_en,
                "score": round(item.score, 4),
                "matched_fields": list(item.matched_fields),
            }
            for item in result.results
        ],
    }


# 按英文名从进程内矿物缓存取完整资料。
def get_mineral_detail(name_en: str) -> dict:
    key = name_en.lower()
    doc = next(
        (item for item in load_minerals() if str(item.get("name_en", "")).lower() == key),
        None,
    )
    if doc is None:
        return {"error": f"矿物库中不存在：{name_en}"}

    fields = (
        "name_zh", "name_en", "formula", "mineral_class", "crystal_system",
        "hardness_min", "hardness_max", "streak", "luster", "cleavage",
        "specific_gravity_min", "specific_gravity_max", "description_zh",
        "key_identifiers", "visual_features",
    )
    return {field: doc.get(field) for field in fields if doc.get(field) not in (None, "", [])}


# 计算两条反射率曲线的皮尔逊相关系数；不判定矿物种类。
def compare_spectrum(spectrum_a: list[float], spectrum_b: list[float]) -> dict:
    n = min(len(spectrum_a), len(spectrum_b))
    if n == 0:
        return {"error": "光谱数据为空"}

    mean_a = sum(spectrum_a[:n]) / n
    mean_b = sum(spectrum_b[:n]) / n
    numerator = sum(
        (a - mean_a) * (b - mean_b)
        for a, b in zip(spectrum_a[:n], spectrum_b[:n])
    )
    den_a = sum((a - mean_a) ** 2 for a in spectrum_a[:n]) ** 0.5
    den_b = sum((b - mean_b) ** 2 for b in spectrum_b[:n]) ** 0.5
    score = 0.0 if den_a == 0 or den_b == 0 else numerator / (den_a * den_b)
    return {"pcc": round(score, 4)}
