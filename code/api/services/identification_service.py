"""识别服务的 HTTP 适配层：Pydantic 请求 → 领域调用 → Pydantic 响应。

这里不含业务规则，也不碰 MongoDB；识别逻辑全部在 engine.identification。
"""

import time

from api.schemas import IdentifyRequest, IdentifyResponse, MatchResultOut
from engine.identification import identify as run_identification


def has_input(request: IdentifyRequest) -> bool:
    """判断请求是否至少提供了一项可用于匹配的输入。

    参数:
        request: 统一识别请求。
    返回:
        描述非空或 properties 有非默认字段时返回 True，否则 False。
        `exclude_defaults=True` 让全空表单直接判定为空，不必逐个字段比对。
    """
    if request.description and request.description.strip():
        return True
    return bool(request.properties.model_dump(exclude_defaults=True, exclude_none=True))


def _to_output(results: list) -> list[MatchResultOut]:
    """把领域层的 MatchResult 列表转换成响应模型。

    参数:
        results: engine.physical_filter.MatchResult 列表，已按得分降序。
    返回:
        MatchResultOut 列表；matched_fields 与 details 复制成新列表/字典，
        避免 dataclass 与 Pydantic 模型共享可变对象。
    """
    return [
        MatchResultOut(
            name_zh=result.name_zh,
            name_en=result.name_en,
            score=result.score,
            matched_fields=list(result.matched_fields),
            details=dict(result.details),
        )
        for result in results
    ]


def identify(request: IdentifyRequest) -> IdentifyResponse:
    """把 HTTP 请求转成领域调用，并把结果包装成响应模型。

    参数:
        request: 统一识别请求；properties 展开成扁平字典传给领域层。
    返回:
        IdentifyResponse，其中 response_time_ms 是本次调用的服务端耗时，
        extracted 与 interpretation 在纯规则识别时为空字典/空串。
    """
    started = time.perf_counter()
    result = run_identification(
        explicit=request.properties.model_dump(),
        description=request.description or "",
        top_k=request.top_k,
    )
    return IdentifyResponse(
        results=_to_output(result.results),
        extracted=result.extracted,
        interpretation=result.interpretation,
        response_time_ms=round((time.perf_counter() - started) * 1000, 2),
    )
