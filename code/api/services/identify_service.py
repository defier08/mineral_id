"""识别服务 — 桥接 FastAPI 与引擎层"""

from engine.nl_identify import identify_nl
from engine.cascade_pipeline import CascadePipeline

from api.schemas import MatchResultOut, PhysicalRequest, PhysicalResponse, NLResponse


def identify_physical(req: PhysicalRequest) -> PhysicalResponse:
    """物理性质识别 — 通过级联管道调用规则通道"""
    properties = {}
    if req.hardness is not None:
        properties["hardness"] = req.hardness
    if req.hardness_range:
        properties["hardness_range"] = req.hardness_range
    if req.streak:
        properties["streak"] = req.streak
    if req.luster:
        properties["luster"] = req.luster
    if req.cleavage:
        properties["cleavage"] = req.cleavage
    if req.fracture:
        properties["fracture"] = req.fracture
    if req.specific_gravity is not None:
        properties["specific_gravity"] = req.specific_gravity
    if req.crystal_system:
        properties["crystal_system"] = req.crystal_system
    if req.crystal_habit:
        properties["crystal_habit"] = req.crystal_habit
    if req.color:
        properties["color"] = req.color
    if req.transparency:
        properties["transparency"] = req.transparency
    if req.reaction_to_hcl:
        properties["reaction_to_hcl"] = req.reaction_to_hcl
    if req.magnetism:
        properties["magnetism"] = req.magnetism
    if req.fluorescence:
        properties["fluorescence"] = req.fluorescence

    pipeline = CascadePipeline()
    result = pipeline.identify(properties=properties, top_k=req.top_k)

    return PhysicalResponse(results=[
        MatchResultOut(
            name_zh=c.name_zh,
            name_en=c.name_en,
            score=float(c.score),
            matched_fields=list(c.matched_fields) or ["physical"],
            details={
                "source": c.source or "cascade",
                "rank": str(c.rank),
            },
        )
        for c in result.candidates
    ])


def identify_natural_language(description: str, top_k: int = 10) -> NLResponse:
    """自然语言识别 — LLM 提取 + 规则匹配 + LLM 解读"""
    results, extracted, interpretation = identify_nl(description, top_k=top_k)
    return NLResponse(
        results=[
            MatchResultOut(
                name_zh=r.name_zh,
                name_en=r.name_en,
                score=float(r.score),
                matched_fields=list(r.matched_fields),
                details=dict(r.details),
            )
            for r in results
        ],
        extracted=extracted if isinstance(extracted, dict) else dict(extracted or {}),
        interpretation=interpretation or "",
    )
