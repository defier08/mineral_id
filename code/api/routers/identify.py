"""识别路由 — /api/identify/*

设计文稿 v4.0 API:
    POST /api/v1/identify — 统一识别接口
    支持: 照片 + 物理性质 + 光谱 + 坐标
    级联管道: 规则引擎 → 光谱验证 → 视觉排序 → 互斥约束
"""

import uuid

from fastapi import APIRouter, HTTPException

from api.schemas import (
    NLRequest,
    NLResponse,
    PhysicalRequest,
    PhysicalResponse,
    IdentifyRequest,
    IdentifyResponse,
    CandidateOut,
    PipelineStageOut,
)
from api.services.identify_service import identify_natural_language, identify_physical
from engine.cascade_pipeline import cascade_identify

router = APIRouter(prefix="/api/identify", tags=["identify"])


@router.post("/physical", response_model=PhysicalResponse)
def post_physical(req: PhysicalRequest) -> PhysicalResponse:
    """物理性质识别 — 规则引擎匹配"""
    try:
        return identify_physical(req)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"识别失败: {e}")


@router.post("/nl", response_model=NLResponse)
def post_nl(req: NLRequest) -> NLResponse:
    """自然语言识别 — LLM 提取 + 规则匹配 + LLM 解读"""
    if not req.description.strip():
        raise HTTPException(status_code=400, detail="描述不能为空")
    try:
        return identify_natural_language(req.description, top_k=req.top_k)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"自然语言识别失败: {e}")


@router.post("/v1", response_model=IdentifyResponse)
def post_identify_v1(req: IdentifyRequest) -> IdentifyResponse:
    """统一识别接口 — 设计文稿 v4.0 级联管道

    级联流程:
        ① 规则引擎做减法（守门员）
        ② 光谱做验证（如果有）
        ③ 视觉做排序（在缩小的候选池内精排）
        ④ 互斥约束校验 —— 规则引擎否决权高于一切

    请求示例:
    {
        "image": "<base64>",
        "properties": {
            "hardness": {"value": 7, "confidence": "measured"},
            "streak": {"value": "white", "confidence": "measured"}
        },
        "mode": "guided",
        "top_k": 10
    }
    """
    session_id = str(uuid.uuid4())[:8]    # 8 位会话 ID

    image_base64 = req.image              # 用户上传的图片 base64

    # 从 PropertyValue 包装中提取实际值，组装为扁平字典
    properties = {}
    for key, pv in req.properties.items():
        if pv.value is not None:
            properties[key] = pv.value

    try:
        result = cascade_identify(        # 级联管道识别结果
            image_base64=image_base64,
            properties=properties if properties else None,
            spectrum=req.spectrum,
            top_k=req.top_k,
        )

        candidates = []                   # 候选矿物输出列表
        for c in result.candidates:
            candidates.append(CandidateOut(
                rank=c.rank,
                name_zh=c.name_zh,
                name_en=c.name_en,
                formula=c.formula,
                mineral_class=c.mineral_class,
                confidence=c.score,
                pipeline=c.pipeline,
            ))

        stages = []                       # 各阶段执行情况输出列表
        for s in result.stages:
            stages.append(PipelineStageOut(
                stage=s["stage"],
                input_count=s["input_count"],
                output_count=s["output_count"],
                excluded_count=s["excluded_count"],
                details=s.get("details", {}),
                elapsed_ms=s.get("elapsed_ms", 0.0),
            ))

        return IdentifyResponse(
            session_id=session_id,
            candidates=candidates,
            excluded=result.excluded,
            stages=stages,
            next_action=result.next_action,
            response_time_ms=result.response_time_ms,
        )

    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"级联管道识别失败: {e}")
