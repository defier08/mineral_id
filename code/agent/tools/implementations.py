"""原子工具实现：复用现有能力，不引入新模型或新数据来源。"""

import base64
import binascii
from collections import OrderedDict

from engine.retrieval import search_minerals, to_reference
from engine.identification import answer
from engine.spectrum_parser import parse_spectrum
from infra.image_recognition import recognize
from infra.mineral_repository import load_minerals

from .context import remember_minerals, session_images

# 已解析序列的进程内缓存：series_id -> (反射率, 波长或 None)。
# 完整序列动辄上千点，不放进工具返回值，避免把模型上下文挤爆；
# 只保留最近若干条，避免长时间运行后无限增长。
_SERIES: OrderedDict[str, tuple[list[float], list[float] | None]] = OrderedDict()
_SERIES_KEEP = 8


# 按编号识别本次会话里的图片。
#
# 参数:
#     image_id: 用户消息里给出的编号，如 img_1；不传 base64 是因为它动辄
#         几十万字符，进对话会挤爆上下文，模型也无从生成。
# 返回:
#     识别服务的可用状态、标签与置信度；编号不存在或内容为空时返回 error。
def recognize_image(image_id: str) -> dict:
    store = session_images.get()
    if not store:
        return {"error": "本次对话没有上传图片，无法识别。请让用户先上传图片。"}
    image = store.get(image_id)
    if image is None:
        return {
            "error": f"没有编号为 {image_id} 的图片",
            "available_ids": list(store),
        }
    data_url = str(image.get("data") or "")
    if not data_url:
        return {"error": f"图片 {image_id} 内容为空，请让用户重新上传。"}

    raw = data_url.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as error:
        return {"error": f"图片解码失败: {error}"}

    result = recognize([data])
    return {
        "image_id": image_id,
        "available": result.available,
        "message": result.message,
        "predictions": [
            {"label": item.label, "confidence": item.confidence}
            for item in result.predictions
        ],
    }


# 按关键词从矿物库检索资料摘要。
#
# 返回:
#     命中时 result=ok 并带 items；未命中时 result=not_found 与明确说明。
#     空结果必须说清是"库里没有"而不是"调用失败"，否则模型会换个同义词
#     反复重试（实测问天河石连调三次才放弃），既慢又浪费上下文。
def search_mineral(query: str, top_k: int = 3) -> dict:
    docs = search_minerals(query, top_k=top_k)
    items = [to_reference(doc) for doc in docs]
    if not items:
        return {
            "items": [],
            "total": 0,
            "result": "not_found",
            "note": (
                f"矿物库没有与「{query}」匹配的条目。这是检索结论，不是调用失败，"
                "不必换同义词重试。可以直接告知用户库内未收录，"
                "或改用 get_mineral_detail 按英文名查询；"
                "需要的话再结合矿物学常识补充说明并标注为非库内数据。"
            ),
        }
    # 命中即记账：前端知识卡只展示真查到的矿物，不做二次检索
    remember_minerals(items)
    return {"items": items, "total": len(items), "result": "ok"}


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
        return {
            "error": f"矿物库中不存在：{name_en}",
            "hint": "这是检索结论，不是调用失败。可改用 search_mineral 按中文名确认，"
                    "不必换不同拼写反复重试。",
        }

    fields = (
        "name_zh", "name_en", "formula", "mineral_class", "crystal_system",
        "hardness_min", "hardness_max", "streak", "luster", "cleavage",
        "specific_gravity_min", "specific_gravity_max", "description_zh",
        "key_identifiers", "visual_features",
    )
    # 按英文名精确命中，记一条；与 search_mineral 的结果按 name_en 去重
    remember_minerals([to_reference(doc)])
    return {field: doc.get(field) for field in fields if doc.get(field) not in (None, "", [])}


# 解析光谱文本，返回摘要并把完整曲线放进进程内缓存。
#
# 参数:
#     text: 光谱文件全文；工具层不读文件，内容由调用方读入。
#     max_points: 允许的最大采样点数，超过直接报错，不静默截断。
# 返回:
#     成功时含 points、wavelength、reflectance、warnings 与 series_id；
#     数据不可用时返回 error，与其他工具的错误形式保持一致；
#     完整反射率序列不进返回值，改用 series_id 引用，避免挤占模型上下文。
def parse_spectrum_file(text: str, max_points: int = 20000) -> dict:
    result = parse_spectrum(text, max_points=max_points)
    if not result.get("ok"):
        return {
            "error": result.get("error", "光谱解析失败"),
            "warnings": result.get("warnings", []),
        }
    result.pop("ok", None)

    series = result.pop("series", [])
    wavelength_series = result.pop("wavelength_series", None)
    series_id = result["series_id"]

    _SERIES[series_id] = (series, wavelength_series)
    _SERIES.move_to_end(series_id)
    while len(_SERIES) > _SERIES_KEEP:
        _SERIES.popitem(last=False)

    result["series_cached"] = True
    result["note"] = (
        f"完整曲线已缓存为 {series_id}，共 {len(series)} 点；"
        "后续比较可直接引用该编号"
    )
    return result


# 按编号取回已缓存的完整曲线；供后续比较工具使用。
#
# 参数:
#     series_id: parse_spectrum_file 返回的编号。
# 返回:
#     (反射率序列, 波长序列或 None)；编号不存在时返回 (None, None)。
def get_cached_series(series_id: str) -> tuple[list[float] | None, list[float] | None]:
    hit = _SERIES.get(series_id)
    if hit is None:
        return None, None
    _SERIES.move_to_end(series_id)
    return hit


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
