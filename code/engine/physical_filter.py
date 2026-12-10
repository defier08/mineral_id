"""规则引擎 — 物理性质软匹配。

按用户观测的硬度、条痕、光泽等维度对传入的矿物文档逐项加权打分，返回 Top-K。
本模块不读数据库：矿物文档由调用方提供，
规则引擎只关心“怎么打分”，不关心“数据从哪来”。
"""

from dataclasses import dataclass, field


@dataclass
class Observation:
    """用户观测或仪器测量的物理性质，所有字段可选。

    hardness 是单点值，hardness_range 是 (下限, 上限) 区间，两者都给时优先用区间。
    crystal_habit / color / transparency 为列表，其余为字符串或数值。
    None 表示该维度没有观测，打分时直接跳过、不参与权重分摊。
    """

    hardness: float | None = None                              # 莫氏硬度（如 7.0）
    hardness_range: tuple[float, float] | None = None          # 硬度区间（如 (6.5, 7.5)）
    streak: str | None = None                                  # 条痕色（如 "white"）
    luster: str | None = None                                  # 光泽（如 "vitreous"）
    cleavage: str | None = None                                # 解理（如 "perfect"）
    fracture: str | None = None                                # 断口（如 "conchoidal"）
    specific_gravity: float | None = None                      # 比重（如 2.65）
    crystal_system: str | None = None                          # 晶系（如 "hexagonal"）
    crystal_habit: list[str] | None = None                     # 晶习列表
    color: list[str] | None = None                             # 颜色列表
    transparency: list[str] | None = None                      # 透明度列表
    reaction_to_hcl: str | None = None                         # HCl 反应
    magnetism: str | None = None                               # 磁性
    fluorescence: str | None = None                            # 荧光


@dataclass
class MatchResult:
    """单个矿物的匹配结果。

    score 是各维度权重之和（0.0-1.0）；matched_fields 记录得分 > 0 的维度名，
    details 保存每个维度的中文打分说明，供 LLM 解读与前端展示。
    """

    name_zh: str
    name_en: str
    score: float
    matched_fields: list[str] = field(default_factory=list)
    details: dict[str, str] = field(default_factory=dict)


# 权重总和为 1.0。cleavage / fracture / reaction_to_hcl / magnetism /
# fluorescence 暂不参与打分，等有可靠的模糊匹配规则后再补。
DEFAULT_WEIGHTS = {
    "hardness": 0.20,            # 区分力最强
    "streak": 0.15,
    "luster": 0.15,
    "specific_gravity": 0.10,
    "crystal_system": 0.15,
    "color": 0.10,
    "crystal_habit": 0.05,
    "key_identifiers": 0.10,
}


# 按硬度区间重叠程度打分（Jaccard-like）。
#
# 参数:
#     obs: 观测对象，用 hardness_range 或 hardness 确定观测区间。
#     mineral: 矿物文档，需含 hardness_min / hardness_max。
#     weight: 该维度的满分权重。
# 返回:
#     `(得分, 说明)`。观测区间被数据库区间包含、或反过来包含，均给满分；
#     部分重叠按 交集长度 / 并集长度 折算；完全不重叠或数据缺失得 0 分。
def _score_hardness(obs: Observation, mineral: dict, weight: float) -> tuple[float, str]:
    if obs.hardness is None and obs.hardness_range is None:
        return 0.0, ""

    # 单值输入时把上下限设成同一个数，后续统一按区间处理
    if obs.hardness_range:
        obs_min, obs_max = obs.hardness_range
    else:
        obs_min = obs_max = obs.hardness

    db_min = mineral.get("hardness_min")
    db_max = mineral.get("hardness_max")
    if db_min is None or db_max is None:
        return 0.0, ""

    if obs_min >= db_min and obs_max <= db_max:
        return weight, f"硬度精确命中: 观测{obs_min}-{obs_max} ⊆ DB[{db_min}-{db_max}]"

    if obs_min <= db_min and obs_max >= db_max:
        return weight, f"硬度包含DB: 观测{obs_min}-{obs_max} ⊇ DB[{db_min}-{db_max}]"

    overlap_min = max(obs_min, db_min)
    overlap_max = min(obs_max, db_max)
    if overlap_min > overlap_max:
        gap = overlap_min - overlap_max
        return 0.0, f"硬度不匹配: 观测{obs_min}-{obs_max}, DB{db_min}-{db_max}, 差距{gap:.1f}"

    intersection = overlap_max - overlap_min
    union = max(obs_max, db_max) - min(obs_min, db_min)
    # 两个区间都退化成同一点时并集为 0，视为完全重合
    score = 1.0 if union == 0 else intersection / union

    return score * weight, f"硬度部分重叠: 观测{obs_min}-{obs_max} ∩ DB[{db_min}-{db_max}] = {score:.2f}"


# 枚举值匹配打分（条痕、光泽、晶系共用）。
#
# 参数:
#     obs_val: 用户观测值，None 表示未填。
#     db_val: 数据库值，非字符串时跳过。
#     field_name: 维度名，用于生成说明文字。
#     weight: 该维度的满分权重。
# 返回:
#     `(得分, 说明)`。忽略大小写与首尾空格；完全相等给满分，
#     观测值是数据库值的子串（如 "vitreous" ⊂ "vitreous to pearly"）给 70%。
def _score_exact_match(obs_val: str | None, db_val: str, field_name: str, weight: float) -> tuple[float, str]:
    if obs_val is None:
        return 0.0, ""
    if not isinstance(db_val, str):
        return 0.0, f"{field_name}: DB 值非字符串，跳过"
    obs_lower = obs_val.strip().lower()
    db_lower = db_val.strip().lower()
    if obs_lower == db_lower:
        return weight, f"{field_name} 精确匹配: '{obs_val}' = '{db_val}'"
    if obs_lower in db_lower:
        return weight * 0.7, f"{field_name} 部分匹配: '{obs_val}' ⊆ '{db_val}'"
    return 0.0, f"{field_name} 不匹配: '{obs_val}' ≠ '{db_val}'"


# 按比重与数据库中值的相对距离打分。
#
# 参数:
#     obs: 观测对象，使用 specific_gravity。
#     mineral: 矿物文档，需含 specific_gravity_min / max。
#     weight: 该维度的满分权重。
# 返回:
#     `(得分, 说明)`。得分 = max(0, 1 - |观测值 - 中值| / 中值) × 权重；
#     缺字段或中值为 0 时得 0 分，避免除零。
def _score_specific_gravity(obs: Observation, mineral: dict, weight: float) -> tuple[float, str]:
    if obs.specific_gravity is None:
        return 0.0, ""
    db_min = mineral.get("specific_gravity_min")
    db_max = mineral.get("specific_gravity_max")
    if db_min is None or db_max is None:
        return 0.0, ""
    db_mid = (db_min + db_max) / 2
    if db_mid == 0:
        return 0.0, ""
    distance = abs(obs.specific_gravity - db_mid) / db_mid
    score = max(0.0, 1.0 - distance)
    return score * weight, f"比重: obs={obs.specific_gravity:.2f}, db_range=[{db_min:.2f}, {db_max:.2f}], 距离={distance:.3f}"


# 集合重叠打分（颜色、晶习等列表维度共用）。
#
# 参数:
#     obs_vals: 用户选中的值列表，空表示未填。
#     db_vals: 数据库的值列表，也兼容单个字符串。
#     field_name: 维度名，用于生成说明文字。
#     weight: 该维度的满分权重。
# 返回:
#     `(得分, 说明)`。得分 = 交集大小 / 观测集大小 × 权重，
#     即以「用户看到的特征在库里出现多少」为准，不被库里冗长的取值列表稀释。
def _score_set_overlap(obs_vals: list[str] | None, db_vals: list[str], field_name: str, weight: float) -> tuple[float, str]:
    if not obs_vals:
        return 0.0, ""
    if not db_vals:
        return 0.0, ""

    obs_set = {v.strip().lower() for v in obs_vals}
    db_set = {v.strip().lower() for v in db_vals} if isinstance(db_vals, list) else {db_vals.strip().lower()}
    intersection = obs_set & db_set
    if not intersection:
        return 0.0, f"{field_name}: 无交集 obs={obs_set}, db={db_set}"

    score = len(intersection) / len(obs_set)
    return score * weight, f"{field_name}: 交集 {intersection} ({len(intersection)}/{len(obs_set)})"


# 按关键鉴定特征里的硬度 token 打分。
#
# 参数:
#     obs: 观测对象，使用 hardness（整数部分）。
#     mineral: 矿物文档，读取 key_identifiers 列表。
#     weight: 该维度的满分权重。
# 返回:
#     `(得分, 说明)`。每条含「硬度7」或「硬度 7」的特征计 0.3 分，
#     总分封顶 1.0 后乘以权重；没有硬度观测时得 0 分。
def _score_key_identifiers(obs: Observation, mineral: dict, weight: float) -> tuple[float, str]:
    key_ids = mineral.get("key_identifiers", [])
    if not key_ids:
        return 0.0, ""

    if obs.hardness is None:
        return 0.0, ""

    matched_tokens = []
    h = int(obs.hardness)
    for ki in key_ids:
        if f"硬度{h}" in ki or f"硬度 {h}" in ki:
            matched_tokens.append(ki)

    score = min(1.0, len(matched_tokens) * 0.3)
    detail = f"关键特征命中: {matched_tokens}" if matched_tokens else "关键特征无命中"
    return score * weight, detail


# 把单个维度的得分并入总分，并记录命中与说明。
#
# 参数:
#     total: 当前累计总分。
#     matched_fields: 命中维度名列表，会就地追加。
#     details: 维度说明字典，会就地写入。
#     field_name: 本次打分的维度名。
#     score: 本次得分，只有 > 0 才计入总分并标记命中。
#     detail: 本次打分说明，非空才写入 details。
# 返回:
#     累加后的总分。各维度共用这段逻辑，避免 _match_single 里重复八段样板。
def _accumulate_score(
    total: float,
    matched_fields: list[str],
    details: dict[str, str],
    field_name: str,
    score: float,
    detail: str,
) -> float:
    if score > 0:
        total += score
        matched_fields.append(field_name)
    if detail:
        details[field_name] = detail
    return total


class PhysicalFilter:
    """基于物理性质的矿物匹配过滤器。

    构造参数:
        minerals: 待打分的矿物文档列表，由调用方从仓库读取。
        weights: 各维度权重；缺省项沿用 DEFAULT_WEIGHTS。
    """

    # 初始化过滤器。
    #
    # 参数:
    #     minerals: 待打分的矿物文档。
    #     weights: 自定义权重，只传需要覆盖的维度即可。
    def __init__(self, minerals: list[dict], weights: dict[str, float] | None = None):
        self.minerals = minerals
        self.weights = {**DEFAULT_WEIGHTS, **(weights or {})}

    # 对全部矿物打分并返回得分最高的若干条。
    #
    # 参数:
    #     obs: 观测性质，未填的维度自动跳过。
    #     top_k: 期望返回的条数，内部限制在 1-100。
    # 返回:
    #     按 score 降序的 MatchResult 列表，最多 top_k 条；
    #     矿物列表为空或所有得分都为 0 时返回空列表。
    def match(self, obs: Observation, top_k: int = 10) -> list[MatchResult]:
        top_k = max(1, min(100, top_k))
        if not self.minerals:
            return []

        results = []
        for m in self.minerals:
            result = self._match_single(obs, m)
            if result.score > 0:
                results.append(result)

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]

    # 对单个矿物逐维度打分并汇总。
    #
    # 参数:
    #     obs: 观测性质。
    #     mineral: 单条矿物文档。
    # 返回:
    #     MatchResult，score 保留 4 位小数，另附命中维度与各维度说明。
    def _match_single(self, obs: Observation, mineral: dict) -> MatchResult:
        total = 0.0
        matched_fields = []
        details = {}

        weights = self.weights

        # 硬度（支持单点值与区间两种输入）
        score, detail = _score_hardness(obs, mineral, weights["hardness"])
        total = _accumulate_score(total, matched_fields, details, "hardness", score, detail)

        score, detail = _score_exact_match(obs.streak, mineral.get("streak", ""), "streak", weights["streak"])
        total = _accumulate_score(total, matched_fields, details, "streak", score, detail)

        score, detail = _score_exact_match(obs.luster, mineral.get("luster", ""), "luster", weights["luster"])
        total = _accumulate_score(total, matched_fields, details, "luster", score, detail)

        score, detail = _score_exact_match(obs.crystal_system, mineral.get("crystal_system", ""), "crystal_system", weights["crystal_system"])
        total = _accumulate_score(total, matched_fields, details, "crystal_system", score, detail)

        score, detail = _score_specific_gravity(obs, mineral, weights["specific_gravity"])
        total = _accumulate_score(total, matched_fields, details, "specific_gravity", score, detail)

        score, detail = _score_set_overlap(obs.color, mineral.get("color_typical", []), "color", weights["color"])
        total = _accumulate_score(total, matched_fields, details, "color", score, detail)

        score, detail = _score_set_overlap(obs.crystal_habit, mineral.get("crystal_habit", []), "crystal_habit", weights["crystal_habit"])
        total = _accumulate_score(total, matched_fields, details, "crystal_habit", score, detail)

        score, detail = _score_key_identifiers(obs, mineral, weights["key_identifiers"])
        total = _accumulate_score(total, matched_fields, details, "key_identifiers", score, detail)

        return MatchResult(
            name_zh=mineral.get("name_zh", ""),
            name_en=mineral.get("name_en", ""),
            score=round(total, 4),
            matched_fields=matched_fields,
            details=details,
        )
