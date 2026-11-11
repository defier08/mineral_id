"""问答编排：把领域层结果、检索资料与附件状态组装成一次响应。

这一层不调用 LLM，因此整条快速问答链路保持在毫秒级。
"""

import base64
import time

from api.schemas import (
    AskRequest, AskResponse, CandidateOut, ImageAttachment,
    ImageStatusOut, ReferenceOut,
)
from api.services.chat_service import reference_item, search_minerals
from engine.identification import answer
from engine.image_recognition import recognize
from engine.physical_filter import MatchResult

TOP_K = 5


def _decode_images(attachments: list[ImageAttachment]) -> list[bytes]:
    """把附件里的 base64 解成字节列表。

    参数:
        attachments: 前端传来的图片附件；data 为空的只计入数量。
    返回:
        图片字节列表；兼容带 `data:image/...;base64,` 前缀的写法。
    """
    return [
        base64.b64decode(item.data.split(",", 1)[-1])
        for item in attachments
        if item.data
    ]


def _to_candidate(result: MatchResult) -> CandidateOut:
    """把领域层 MatchResult 转成响应模型。

    参数:
        result: 单个矿物的匹配结果。
    返回:
        CandidateOut；matched_fields 与 details 均复制一份，避免共享可变对象。
    """
    return CandidateOut(
        name_zh=result.name_zh,
        name_en=result.name_en,
        score=result.score,
        matched_fields=list(result.matched_fields),
        details=dict(result.details),
    )


def _lookup_summary(references: list[ReferenceOut]) -> str:
    """给对比型提问生成一句模板化说明。

    参数:
        references: 检索到的矿物资料摘要。
    返回:
        中文提示；无资料时引导用户补充可打分的性质。
    """
    if not references:
        return "没找到相关矿物资料。可以描述硬度、条痕、光泽等特征，或直接点名矿物。"
    names = "、".join(item.name_zh for item in references[:3])
    return f"检索到与提问相关的矿物：{names}。想做精确匹配，可以补充硬度、条痕、光泽等性质。"


def ask(request: AskRequest) -> AskResponse:
    """执行一次快速问答。

    参数:
        request: 一句提问，可附图片与光谱数据（两者当前都不参与匹配）。
    返回:
        AskResponse。抽到性质时走规则打分返回 candidates；
        否则走名称检索返回 references；response_time_ms 是服务端耗时。
    """
    started = time.perf_counter()
    result = answer(request.question, top_k=TOP_K)
    candidates = [_to_candidate(item) for item in result.results]

    if candidates:
        references = []
        source = "rules"
        summary = result.summary
    else:
        references = [ReferenceOut(**reference_item(doc)) for doc in search_minerals(request.question, top_k=3)]
        source = "lookup"
        summary = _lookup_summary(references)

    image_result = recognize(_decode_images(request.images))
    return AskResponse(
        question=request.question,
        source=source,
        extracted=result.extracted,
        summary=summary,
        candidates=candidates,
        references=references,
        images=ImageStatusOut(
            attached=len(request.images),
            available=image_result.available,
            message=image_result.message,
        ),
        spectrum_received=request.spectrum is not None,
        response_time_ms=round((time.perf_counter() - started) * 1000, 2),
    )
