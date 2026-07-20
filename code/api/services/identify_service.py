"""识别服务 — 桥接 FastAPI 与 agent 融合层"""

from engine.nl_identify import identify_nl
from agent import FusionEngine, FusionInput
from engine.physical_filter import Observation

from api.schemas import MatchResultOut, PhysicalRequest, PhysicalResponse, NLResponse


def _result_to_out(r) -> MatchResultOut:
    return MatchResultOut(
        name_zh=r.name_zh,
        name_en=r.name_en,
        score=float(r.score),
        matched_fields=list(r.matched_fields),
        details=dict(r.details),
    )


def _fusion_candidates_to_results(candidates: list[dict]) -> list[MatchResultOut]:
    """将 FusionResult.candidates 转为 API 响应格式"""
    out = []                             # 转换后的响应列表
    for c in candidates:
        channel_scores = c.get("channel_scores", {})                # 各通道得分字典
        physical_score = channel_scores.get("physical", c.get("fused_score", 0))  # 物理通道得分
        fused = c.get("fused_score", 0)                              # 融合后得分
        verdict = c.get("verdict", "")                               # 通道判定信息
        channels_str = ", ".join(c.get("active_channels", []))      # 激活通道字符串
        score_str = ", ".join(f"{ch}={sc:.3f}" for ch, sc in channel_scores.items())  # 各通道得分字符串
        out.append(MatchResultOut(
            name_zh=c["mineral_name_zh"],
            name_en=c["mineral_name_en"],
            score=float(physical_score),
            matched_fields=c.get("active_channels", []),
            details={
                "fused_score": f"{fused:.3f}",
                "verdict": verdict,
                "channel_scores": score_str,
                "active_channels": channels_str,
            },
        ))
    return out


def identify_physical(req: PhysicalRequest) -> PhysicalResponse:
    """物理性质识别 — 通过融合引擎调用规则通道"""
    hardness_range = None                # 硬度范围元组
    if req.hardness_range and len(req.hardness_range) == 2:
        hardness_range = (req.hardness_range[0], req.hardness_range[1])

    obs = Observation(                   # 构造观测对象
        hardness=req.hardness,
        hardness_range=hardness_range,
        streak=req.streak,
        luster=req.luster,
        cleavage=req.cleavage,
        fracture=req.fracture,
        specific_gravity=req.specific_gravity,
        crystal_system=req.crystal_system,
        crystal_habit=req.crystal_habit,
        color=req.color,
        transparency=req.transparency,
        reaction_to_hcl=req.reaction_to_hcl,
        magnetism=req.magnetism,
        fluorescence=req.fluorescence,
    )

    engine = FusionEngine()              # 融合引擎实例
    result = engine.fuse(FusionInput(properties=obs))   # 融合识别结果
    return PhysicalResponse(results=_fusion_candidates_to_results(result.candidates))


def identify_natural_language(description: str, top_k: int = 10) -> NLResponse:
    """自然语言识别 — LLM 提取 + 规则匹配 + LLM 解读"""
    results, extracted, interpretation = identify_nl(description, top_k=top_k)
    return NLResponse(
        results=[_result_to_out(r) for r in results],
        extracted=extracted if isinstance(extracted, dict) else dict(extracted or {}),
        interpretation=interpretation or "",
    )
