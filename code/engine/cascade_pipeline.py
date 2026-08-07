"""级联过滤管道 — 设计文稿 v4.0 核心架构

设计文稿核心思想:
    "规则做减法，光谱做验证，视觉做排序，GNN做独立推断。不融合，各司其职。"

级联流程:
    ① 规则引擎做减法（守门员）—— 从200种过滤到20~50种
    ② 光谱做验证（如果有）—— 从候选池缩小到5~15种
    ③ 视觉做排序（在缩小的候选池内精排）
    ④ 互斥约束校验 —— 规则引擎否决权高于一切

互斥约束示例:
    视觉 Top-1 = 黄铁矿 (硬度 6-6.5)
    用户报告硬度 = 3 (实测)
    → 规则引擎否决: 硬度不匹配
    → 递补视觉 Top-2 = 方铅矿 (硬度 2.5-3) ✓

通道缺失处理:
    - 仅照片: 跳过①②，视觉全库搜索
    - 照片+硬度: ①过滤 → ③精排
    - 照片+硬度+光谱: ①过滤 → ②验证 → ③精排
    - 仅物理性质: ①过滤 → 输出候选列表 + 引导追问
"""

import time
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

from db.connection import get_collection
from engine.physical_filter import PhysicalFilter, Observation


@dataclass
class PipelineStage:
    """管道阶段结果（记录每一阶段的过滤情况）"""
    stage: str                            # 阶段名: rule_filter / spectral_verify / vision_rank / constraint_check
    input_count: int                      # 本阶段输入候选数
    output_count: int                     # 本阶段输出候选数
    excluded_count: int                   # 本阶段排除候选数
    details: Dict[str, Any] = field(default_factory=dict)   # 阶段详情（如使用的属性、视觉分数等）
    elapsed_ms: float = 0.0               # 本阶段耗时（毫秒）


@dataclass
class CascadeCandidate:
    """级联管道中的候选矿物"""
    name_zh: str                           # 中文名
    name_en: str                           # 英文名（主键）
    formula: str                           # 化学式
    mineral_class: str                     # 矿物大类（如硅酸盐、氧化物）
    score: float = 0.0                     # 综合得分 0.0~1.0
    rank: int = 0                          # 排名（从 1 开始）
    source: str = ""                       # 来源标记: cascade / vision_only / rule_only
    matched_fields: List[str] = field(default_factory=list)  # 命中的物理性质维度
    pipeline: Dict[str, Any] = field(default_factory=dict)  # 各阶段在该候选上的耗时与计数
    excluded: bool = False                 # 是否被互斥约束否决
    exclusion_reason: str = ""             # 否决原因


@dataclass
class CascadeResult:
    """级联管道完整结果"""
    candidates: List[CascadeCandidate]     # 最终候选列表（已排序，截断到 top_k）
    stages: List[PipelineStage]            # 各阶段执行详情
    excluded: List[Dict[str, str]] = field(default_factory=list)  # 被排除的矿物及原因
    next_action: Optional[Dict[str, Any]] = None   # 下一步建议（引导用户补充测试）
    response_time_ms: float = 0.0          # 端到端耗时（毫秒）


class CascadePipeline:
    """级联过滤管道 — 设计文稿 v4.0 实现"""

    def __init__(self, use_supervised: bool = True):
        self.collection = get_collection("minerals")          # MongoDB minerals 集合
        self.physical_filter = PhysicalFilter(self.collection)  # 规则引擎实例
        self.total_minerals = self.collection.count_documents({})  # 数据库矿物总数

        # 监督精排器（懒加载）
        self.use_supervised = use_supervised
        self._supervised_ranker = None

    def identify(
        self,
        image_base64: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        spectrum: Optional[str] = None,
        top_k: int = 10,
    ) -> CascadeResult:
        """级联管道主入口

        Parameters
        ----------
        image_base64 : str, optional
            照片的 base64 编码
        properties : dict, optional
            物理性质字典，包含 hardness, streak, luster 等
        spectrum : str, optional
            光谱数据（CSV格式）
        top_k : int
            返回前 K 个结果（已验证范围 1-100）

        Returns
        -------
        CascadeResult
            包含候选列表、管道阶段详情、排除项和下一步建议
        """
        start_time = time.time()       # 管道起始时间戳
        stages = []                    # 各阶段执行详情列表
        excluded = []                  # 被排除矿物列表（含原因）

        # 边界处理：top_k 范围
        top_k = max(1, min(100, top_k))

        pool = list(self.collection.find())  # 当前候选池（每阶段会缩减）
        pool_size = len(pool)                # 原始矿物总数

        # 边界处理：空数据库
        if not pool:
            return CascadeResult(
                candidates=[],
                stages=[],
                excluded=[],
                next_action={"type": "error", "message": "矿物数据库为空"},
                response_time_ms=(time.time() - start_time) * 1000,
            )

        rule_scores = {}
        rule_matched = {}
        if properties:
            stage1_result = self._stage1_rule_filter(pool, properties)  # 阶段①结果
            stages.append(stage1_result)
            pool = stage1_result["filtered_pool"]   # 缩减后的候选池
            excluded.extend(stage1_result["excluded"])
            rule_scores = stage1_result.get("rule_scores", {})
            rule_matched = stage1_result.get("rule_matched", {})

        if spectrum and pool:
            stage2_result = self._stage2_spectrum_verify(pool, spectrum)  # 阶段②结果
            stages.append(stage2_result)
            pool = stage2_result["filtered_pool"]
            excluded.extend(stage2_result["excluded"])

        if image_base64 and pool:
            stage3_result = self._stage3_vision_rank(image_base64, pool)  # 阶段③结果
            stages.append(stage3_result)
            pool = stage3_result["ranked_pool"]    # 视觉排序后的候选池

        if properties and image_base64 and pool:
            stage4_result = self._stage4_constraint_check(pool, properties)  # 阶段④结果
            stages.append(stage4_result)
            pool = stage4_result["filtered_pool"]
            excluded.extend(stage4_result["excluded"])

        candidates = self._build_candidates(      # 构建最终候选列表
            pool, stages, top_k,
            rule_scores=rule_scores,
            rule_matched=rule_matched,
            has_image=bool(image_base64),
        )

        next_action = self._suggest_next_action(properties, image_base64, len(candidates))  # 下一步建议

        response_time_ms = (time.time() - start_time) * 1000   # 端到端耗时

        return CascadeResult(
            candidates=candidates,
            stages=stages,
            excluded=excluded,
            next_action=next_action,
            response_time_ms=response_time_ms,
        )

    def _stage1_rule_filter(
        self, pool: List[Dict], properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """阶段①：规则引擎做减法（守门员）

        设计文稿:
            规则引擎 ──── 候选池: 200种
            硬度 × 条痕 × 光泽 × 晶系 × 产状
            软匹配过滤，不匹配的直接排除
            候选池 → 20~50种
        """
        start = time.time()   # 阶段起始时间戳

        # 构造用户观测对象（从 properties dict 提取字段）
        obs = Observation(
            hardness=properties.get("hardness"),
            hardness_range=properties.get("hardness_range"),
            streak=properties.get("streak"),
            luster=properties.get("luster"),
            cleavage=properties.get("cleavage"),
            fracture=properties.get("fracture"),
            specific_gravity=properties.get("specific_gravity"),
            crystal_system=properties.get("crystal_system"),
            crystal_habit=properties.get("crystal_habit"),
            color=properties.get("color"),
            transparency=properties.get("transparency"),
            reaction_to_hcl=properties.get("reaction_to_hcl"),
            magnetism=properties.get("magnetism"),
            fluorescence=properties.get("fluorescence"),
        )

        results = self.physical_filter.match(obs, top_k=len(pool))  # 规则引擎打分结果

        matched_names = {r.name_en for r in results}                 # 通过规则的矿物英文名集合
        filtered_pool = [m for m in pool if m["name_en"] in matched_names]  # 本阶段保留的候选池

        excluded = []   # 被排除矿物列表
        for m in pool:
            if m["name_en"] not in matched_names:
                excluded.append({
                    "name_zh": m.get("name_zh", m.get("name_en", "")),
                    "name_en": m.get("name_en", ""),
                    "reason": f"规则引擎过滤: 物理性质不匹配",
                })

        elapsed_ms = (time.time() - start) * 1000   # 阶段耗时（毫秒）

        return {
            "stage": "rule_filter",
            "input_count": len(pool),
            "output_count": len(filtered_pool),
            "excluded_count": len(excluded),
            "filtered_pool": filtered_pool,
            "excluded": excluded,
            "rule_scores": {r.name_en: r.score for r in results},
            "rule_matched": {r.name_en: r.matched_fields for r in results},
            "details": {
                "used_properties": [k for k, v in properties.items() if v is not None],
            },
            "elapsed_ms": elapsed_ms,
        }

    def _stage2_spectrum_verify(
        self, pool: List[Dict], spectrum: str
    ) -> Dict[str, Any]:
        """阶段②：光谱做验证（预留接口）

        设计文稿:
            光谱匹配 ──── 如果有光谱数据
            候选池内做余弦+皮尔逊+峰匹配
            候选池 → 5~15种
            无光谱 → 跳过
        """
        start = time.time()

        filtered_pool = pool
        excluded = []

        elapsed_ms = (time.time() - start) * 1000

        return {
            "stage": "spectral_verify",
            "input_count": len(pool),
            "output_count": len(filtered_pool),
            "excluded_count": len(excluded),
            "filtered_pool": filtered_pool,
            "excluded": excluded,
            "details": {"status": "spectrum_verification_not_implemented"},
            "elapsed_ms": elapsed_ms,
        }

    def _stage3_vision_rank(
        self, image_base64: str, pool: List[Dict]
    ) -> Dict[str, Any]:
        """阶段③：视觉做排序（CLIP 零样本召回 + Xception 监督精排）

        设计文稿:
            CLIP (0.30) + Xception (0.35) 加权融合
            CLIP 负责全库召回，Xception 负责 Top-40 精排
            Xception 不可用时降级为纯 CLIP
        """
        from engine.vision_ranker import rank_minerals, CLIP_AVAILABLE

        start = time.time()
        error_msg = None
        vision_scores: Dict[str, float] = {}  # 最终融合分数
        clip_scores: Dict[str, float] = {}    # CLIP 子分数（用于诊断）
        sup_scores: Dict[str, float] = {}     # 监督子分数（用于诊断）

        # ── ③a: CLIP 零样本召回 ──
        if not CLIP_AVAILABLE:
            for m in pool:
                vision_scores[m["name_en"]] = 0.5
                clip_scores[m["name_en"]] = 0.5
            error_msg = "CLIP 模块未安装"
        else:
            try:
                vision_results = rank_minerals(image_base64, pool)
                clip_scores = {r.name_en: r.score for r in vision_results}
            except Exception as e:
                clip_scores = {m["name_en"]: 0.5 for m in pool}
                error_msg = f"CLIP 推理失败: {e}"

        # ── ③b: Xception 监督精排 ──
        if self.use_supervised:
            try:
                if self._supervised_ranker is None:
                    from engine.supervised_ranker import SupervisedRanker
                    self._supervised_ranker = SupervisedRanker()

                # 解码 base64 → PIL Image → 监督精排
                from io import BytesIO
                import base64 as b64
                from PIL import Image
                pil_img = Image.open(BytesIO(b64.b64decode(image_base64)))

                candidates = [m["name_en"] for m in pool]
                sup_scores = self._supervised_ranker.rank(pil_img, candidates, is_path=False)
            except Exception as e:
                # 模型未训练或加载失败 → 降级
                sup_scores = {}
                if not error_msg:
                    error_msg = f"Xception 未就绪: {e}"

        # ── 加权融合 ──
        # 权重: CLIP=0.30, Xception=0.35 (说明书 v4.0)
        # 归一化: 0.30+0.35 = 0.65 总量
        W_CLIP = 0.30 / 0.65    # ≈ 0.4615
        W_SUP = 0.35 / 0.65     # ≈ 0.5385

        for m in pool:
            name = m["name_en"]
            c_score = clip_scores.get(name, 0.5)
            s_score = sup_scores.get(name, 0.0) if sup_scores else 0.0

            if sup_scores and s_score > 0:
                # 两通道都可用 → 加权融合
                vision_scores[name] = W_CLIP * c_score + W_SUP * s_score
            else:
                # 只有 CLIP（Xception 未覆盖此类）
                vision_scores[name] = c_score

        # 按融合分数排序
        ranked_pool = sorted(pool, key=lambda m: vision_scores.get(m["name_en"], 0), reverse=True)

        elapsed_ms = (time.time() - start) * 1000

        return {
            "stage": "vision_rank",
            "input_count": len(pool),
            "output_count": len(ranked_pool),
            "excluded_count": 0,
            "ranked_pool": ranked_pool,
            "excluded": [],
            "details": {
                "vision_scores": vision_scores,
                "clip_scores": clip_scores,
                "supervised_scores": sup_scores if sup_scores else {"status": "unavailable"},
                "model": "CLIP + Xception" if sup_scores else "CLIP ViT-B/32",
                "error": error_msg,
            },
            "elapsed_ms": elapsed_ms,
        }

    def _stage4_constraint_check(
        self, pool: List[Dict], properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """阶段④：互斥约束校验

        设计文稿:
            规则引擎的否决权高于一切——物理测量 > 外观推断

        示例:
            视觉 Top-1 = 黄铁矿 (硬度 6-6.5)
            用户报告硬度 = 3 (实测)
            → 规则引擎否决: 硬度不匹配
            → 递补视觉 Top-2 = 方铅矿 (硬度 2.5-3) ✓
        """
        start = time.time()

        filtered_pool = []   # 通过约束的候选池
        excluded = []        # 被约束否决的矿物列表

        hardness = properties.get("hardness")   # 用户实测硬度（莫氏）
        if hardness is not None:
            for m in pool:
                db_min = m.get("hardness_min")  # 数据库记录的硬度下限
                db_max = m.get("hardness_max")  # 数据库记录的硬度上限
                if db_min is not None and db_max is not None:
                    # 容差 ±1（考虑测量误差），超出即否决
                    if not (db_min - 1 <= hardness <= db_max + 1):
                        excluded.append({
                            "name_zh": m.get("name_zh", m.get("name_en", "")),
                            "name_en": m.get("name_en", ""),
                            "reason": f"互斥约束否决: 硬度不匹配 ({db_min}-{db_max} vs 实测{hardness})",
                        })
                        continue
                filtered_pool.append(m)
        else:
            filtered_pool = pool

        elapsed_ms = (time.time() - start) * 1000

        return {
            "stage": "constraint_check",
            "input_count": len(pool),
            "output_count": len(filtered_pool),
            "excluded_count": len(excluded),
            "filtered_pool": filtered_pool,
            "excluded": excluded,
            "details": {
                "checked_constraints": ["hardness"] if hardness else [],
            },
            "elapsed_ms": elapsed_ms,
        }

    def _build_candidates(
        self, pool: List[Dict], stages: List[Dict], top_k: int,
        rule_scores: Optional[Dict[str, float]] = None,
        rule_matched: Optional[Dict[str, list]] = None,
        has_image: bool = False,
    ) -> List[CascadeCandidate]:
        """构建最终候选列表

        排序核心：无图时以规则引擎分数为准；有图时按设计 0.6 规则 + 0.4 视觉融合。
        （之前错误地只用视觉分数，而无图时视觉分数恒为 0.5 默认值，导致排序失效。）
        """
        candidates = []   # 最终候选列表
        rule_scores = rule_scores or {}
        rule_matched = rule_matched or {}

        # 从阶段③提取视觉分数映射表
        vision_scores = {}
        for stage in stages:
            if stage["stage"] == "vision_rank":
                vision_scores = stage["details"].get("vision_scores", {})
                break

        def _combo_score(m: Dict) -> float:
            name_en = m.get("name_en", "")
            vision_score = vision_scores.get(name_en, 0.5)  # 视觉分数（无视觉通道时默认 0.5）
            rule_score = rule_scores.get(name_en, 0.0)
            if has_image:
                return 0.6 * rule_score + 0.4 * vision_score
            # 无图：以规则分为准；规则分为 0（如仅光谱无性质）才回退视觉默认
            return rule_score if rule_score > 0 else vision_score

        # 先按综合分数降序排序，再截断到 top_k
        # （之前按数据库原序 pool[:top_k] 截断，导致高分的 quartz 被排在 5 名外丢弃）
        ordered = sorted(pool, key=_combo_score, reverse=True)[:top_k]

        for rank, m in enumerate(ordered, 1):
            name_en = m.get("name_en", "")
            score = _combo_score(m)

            # 汇总该候选在各阶段的耗时与计数
            pipeline_info = {}
            for stage in stages:
                pipeline_info[stage["stage"]] = {
                    "input_count": stage["input_count"],
                    "output_count": stage["output_count"],
                    "elapsed_ms": stage["elapsed_ms"],
                }

            candidates.append(CascadeCandidate(
                name_zh=m.get("name_zh", m.get("name_en", "")),
                name_en=name_en,
                formula=m.get("formula", ""),
                mineral_class=m.get("mineral_class", ""),
                score=round(score, 4),
                rank=rank,
                source="cascade",
                matched_fields=rule_matched.get(name_en, []),
                pipeline=pipeline_info,
                excluded=False,
                exclusion_reason="",
            ))

        return candidates

    def _suggest_next_action(
        self, properties: Optional[Dict], image_base64: Optional[str], candidate_count: int
    ) -> Optional[Dict[str, Any]]:
        """根据当前输入状态，建议下一步测试"""
        if not properties and not image_base64:
            return {
                "type": "suggest_test",
                "message": "请提供照片或物理性质（如硬度、条痕、光泽）开始识别",
            }

        if not properties:
            return {
                "type": "suggest_test",
                "message": "建议测量硬度（最有区分力），可将候选池缩小60%以上",
            }

        if not image_base64:
            return {
                "type": "suggest_test",
                "message": "建议上传照片，视觉排序可在候选池中精排",
            }

        if candidate_count == 0:
            return {
                "type": "suggest_test",
                "message": "无匹配矿物，请检查输入性质是否准确",
            }

        if candidate_count > 5:
            missing = []   # 缺失的关键物理性质
            if not properties.get("hardness"):
                missing.append("硬度")
            if not properties.get("streak"):
                missing.append("条痕")
            if not properties.get("luster"):
                missing.append("光泽")

            if missing:
                return {
                    "type": "suggest_test",
                    "message": f"候选较多({candidate_count}种)，建议补充测试: {', '.join(missing)}",
                }

        return None


# ---- 便捷函数 ----

_pipeline: Optional[CascadePipeline] = None   # 全局单例（懒加载）


def get_pipeline() -> CascadePipeline:
    """懒加载级联管道"""
    global _pipeline
    if _pipeline is None:
        _pipeline = CascadePipeline()
    return _pipeline


def cascade_identify(
    image_base64: Optional[str] = None,
    properties: Optional[Dict[str, Any]] = None,
    spectrum: Optional[str] = None,
    top_k: int = 10,
) -> CascadeResult:
    """便捷函数：调用级联管道识别"""
    return get_pipeline().identify(image_base64, properties, spectrum, top_k)