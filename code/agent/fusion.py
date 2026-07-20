"""多通道融合引擎 — 加权融合 + 置信度计算 + 岩石推理

设计文档 v3.1 融合策略:
  - 四个通道按权重加权求和
  - 缺失通道跳过，权重动态重分配
  - 置信度: 物理测量 > 外观推断 > 空间推断
  - 规则通道有否决权（veto power）

当前状态:
  - 规则通道 (physical) 已实现，可独立融合
  - 视觉/光谱/GNN 通道占位，就绪后插拔式接入
"""

import time

from engine.physical_filter import PhysicalFilter

from agent.types import (
    ChannelResult,
    FusionInput,
    FusionResult,
    DEFAULT_CHANNEL_WEIGHTS,
    redistribute_weights,
)


class FusionEngine:
    """多通道融合引擎

    Parameters
    ----------
    weights : dict
        各通道权重，默认使用 DEFAULT_CHANNEL_WEIGHTS
    """

    def __init__(self, weights: dict[str, float] | None = None):
        self.weights = weights or DEFAULT_CHANNEL_WEIGHTS

    def fuse(self, fusion_input: FusionInput) -> FusionResult:
        """融合所有可用通道的结果"""
        t0 = time.perf_counter()

        # 收集各通道结果
        channel_results: dict[str, list[ChannelResult]] = {}

        # ① 视觉通道（待实现）
        if fusion_input.image is not None:
            # TODO: vision_results = vision_channel.identify(fusion_input.image)
            pass

        # ② 规则通道（已实现）
        if fusion_input.properties is not None:
            f = PhysicalFilter()
            matches = f.match(fusion_input.properties, top_k=10)
            channel_results["physical"] = [
                ChannelResult(
                    mineral_name_en=m.name_en,
                    mineral_name_zh=m.name_zh,
                    score=m.score,
                    channel="physical",
                    rank=i + 1,
                    evidence={
                        "matched_fields": m.matched_fields,
                        "details": m.details,
                    },
                )
                for i, m in enumerate(matches)
            ]

        # ③ 光谱通道（待实现）
        if fusion_input.spectrum is not None:
            # TODO: spectrum_results = spectral_channel.match(fusion_input.spectrum)
            pass

        # ④ GNN 通道（待实现）
        if fusion_input.coordinates is not None:
            # TODO: gnn_results = gnn_channel.infer(fusion_input.coordinates)
            pass

        # ── 融合 ──
        result = self._merge(channel_results)
        result.response_time_ms = (time.perf_counter() - t0) * 1000
        return result

    def _merge(self, channel_results: dict[str, list[ChannelResult]]) -> FusionResult:
        """加权融合多个通道的 Top-K 结果"""
        if not channel_results:
            return FusionResult()

        available = list(channel_results.keys())
        active_weights = redistribute_weights(available)

        # 按矿物聚合各通道分数
        mineral_scores: dict[str, dict] = {}  # name_en -> {scores, channels, ...}

        for channel, results in channel_results.items():
            w = active_weights.get(channel, 0.0)
            for r in results:
                key = r.mineral_name_en
                if key not in mineral_scores:
                    mineral_scores[key] = {
                        "name_zh": r.mineral_name_zh,
                        "channel_scores": {},
                        "weighted_sum": 0.0,
                    }
                mineral_scores[key]["channel_scores"][channel] = r.score
                mineral_scores[key]["weighted_sum"] += r.score * w

        # 排序
        ranked = sorted(
            mineral_scores.items(),
            key=lambda x: x[1]["weighted_sum"],
            reverse=True,
        )

        # 构建候选列表
        candidates = []
        for rank, (name_en, data) in enumerate(ranked[:10], 1):
            # 判断通道间一致性
            channel_list = list(data["channel_scores"].keys())
            channel_count = len(channel_list)
            channel_scores = list(data["channel_scores"].values())
            score_variance = (
                max(channel_scores) - min(channel_scores) if channel_count >= 2 else 0
            )

            # verdict 判定
            if channel_count >= 2 and score_variance < 0.15:
                verdict = "agree"  # 多通道一致
            elif channel_count == 1:
                verdict = "single_channel"  # 单通道
            else:
                verdict = "disagree"  # 多通道不一致

            candidates.append(
                {
                    "rank": rank,
                    "mineral_name_zh": data["name_zh"],
                    "mineral_name_en": name_en,
                    "fused_score": round(data["weighted_sum"], 4),
                    "channel_scores": data["channel_scores"],
                    "active_channels": channel_list,
                    "verdict": verdict,
                }
            )

        # 整体置信度
        confidence = self._compute_confidence(candidates, available)

        return FusionResult(
            candidates=candidates,
            confidence=confidence,
            excluded=[],  # 规则通道否决的候选（后续版本实现）
        )

    def _compute_confidence(
        self, candidates: list[dict], active_channels: list[str]
    ) -> float:
        """计算整体置信度

        启发式规则:
          - 多通道一致 → 置信度上调
          - 单通道结果 → 置信度取决于该通道的可靠性
          - Top-1/Top-2 分差大 → 上调
        """
        if not candidates:
            return 0.0

        base = candidates[0]["fused_score"]

        # 多通道加成
        if len(active_channels) >= 2:
            base += 0.05

        # 通道一致性加成
        if candidates[0].get("verdict") == "agree":
            base += 0.05

        # Top-1/Top-2 分差加成
        if len(candidates) >= 2:
            gap = candidates[0]["fused_score"] - candidates[1]["fused_score"]
            base += min(gap * 0.5, 0.1)

        return min(base, 1.0)


# ---- 便捷函数 ----


def identify(fusion_input: FusionInput) -> FusionResult:
    """一句话调用融合引擎"""
    engine = FusionEngine()
    return engine.fuse(fusion_input)
