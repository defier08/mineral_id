"""规则引擎 — 物理性质软匹配

基于用户观测的物理性质（硬度、条痕、光泽等），对矿物数据库做打分排序。

W7 阶段：全量加载 + Python 打分（集合 ~18 条），后续可优化为 MongoDB 聚合管道。
"""

from dataclasses import dataclass, field
from db.connection import get_collection


# ---- 矿物数据缓存 ----

_mineral_cache: list[dict] | None = None
_cache_version: int = 0


def invalidate_mineral_cache():
    """清空矿物缓存 — 种子数据重新导入后调用"""
    global _mineral_cache, _cache_version
    _mineral_cache = None
    _cache_version += 1


# ---- 输入/输出数据结构 ----

@dataclass
class Observation:
    """用户观测或仪器测量的物理性质，所有字段可选"""

    hardness: float | None = None                              # 莫氏硬度（如 7.0）
    hardness_range: tuple[float, float] | None = None          # 用户报范围时用（如 (6.5, 7.5)）
    streak: str | None = None                                  # 条痕色（如 "white"）
    luster: str | None = None                                  # 光泽（如 "vitreous"）
    cleavage: str | None = None                                # 解理（如 "perfect"）
    fracture: str | None = None                                # 断口（如 "conchoidal"）
    specific_gravity: float | None = None                      # 比重（如 2.65）
    crystal_system: str | None = None                          # 晶系（如 "hexagonal"）
    crystal_habit: list[str] | None = None                     # 晶习列表（如 ["prismatic", "massive"]）
    color: list[str] | None = None                             # 颜色列表（如 ["colorless", "white"]）
    transparency: list[str] | None = None                      # 透明度列表（如 ["transparent", "translucent"]）
    reaction_to_hcl: str | None = None                         # HCl 反应（如 "effervescent"）
    magnetism: str | None = None                               # 磁性（如 "weakly magnetic"）
    fluorescence: str | None = None                            # 荧光（如 "fluorescent under UV")


@dataclass
class MatchResult:
    """单条匹配结果"""

    name_zh: str
    name_en: str
    score: float  # 0.0 ~ 1.0
    matched_fields: list[str] = field(default_factory=list)    # 命中的维度名列表
    details: dict[str, str] = field(default_factory=dict)      # 每个维度的打分说明


# ---- 默认权重 ----

DEFAULT_WEIGHTS = {
    "hardness": 0.20,            # 硬度权重（最有区分力）
    "streak": 0.15,              # 条痕权重
    "luster": 0.15,              # 光泽权重
    "specific_gravity": 0.10,    # 比重权重
    "crystal_system": 0.15,      # 晶系权重
    "color": 0.10,               # 颜色权重
    "crystal_habit": 0.05,       # 晶习权重
    "key_identifiers": 0.10,     # 关键鉴定特征权重
    # cleavage/fracture/reaction_to_hcl/magnetism/fluorescence —
    # 留给后续版本做模糊匹配，当前占位为 0
}


# ---- 打分函数 ----

def _score_hardness(obs: Observation, mineral: dict, weight: float) -> tuple[float, str]:
    """硬度范围重叠打分（Jaccard-like）"""
    if obs.hardness is None and obs.hardness_range is None:
        return 0.0, ""

    # 确定观测范围
    if obs.hardness_range:
        obs_min, obs_max = obs.hardness_range    # 观测硬度范围下限/上限
    else:
        obs_min = obs_max = obs.hardness         # 单值输入时上下限相同

    db_min = mineral.get("hardness_min")         # 数据库矿物硬度下限
    db_max = mineral.get("hardness_max")         # 数据库矿物硬度上限
    if db_min is None or db_max is None:
        return 0.0, ""

    # 观测值完全落在 DB 范围内 → 满分
    if obs_min >= db_min and obs_max <= db_max:
        return weight, f"硬度精确命中: 观测{obs_min}-{obs_max} ⊆ DB[{db_min}-{db_max}]"

    # 观测范围完全包含 DB 范围 → 满分
    if obs_min <= db_min and obs_max >= db_max:
        return weight, f"硬度包含DB: 观测{obs_min}-{obs_max} ⊇ DB[{db_min}-{db_max}]"

    # Jaccard-like 部分重叠
    overlap_min = max(obs_min, db_min)           # 重叠区下限
    overlap_max = min(obs_max, db_max)           # 重叠区上限
    if overlap_min > overlap_max:
        # 完全不重叠
        gap = overlap_min - overlap_max          # 两者差距
        return 0.0, f"硬度不匹配: 观测{obs_min}-{obs_max}, DB{db_min}-{db_max}, 差距{gap:.1f}"

    intersection = overlap_max - overlap_min     # 交集长度
    union = max(obs_max, db_max) - min(obs_min, db_min)  # 并集长度
    if union == 0:
        score = 1.0
    else:
        score = intersection / union             # Jaccard 相似度

    return score * weight, f"硬度部分重叠: 观测{obs_min}-{obs_max} ∩ DB[{db_min}-{db_max}] = {score:.2f}"


def _score_exact_match(obs_val: str | None, db_val: str, field_name: str, weight: float) -> tuple[float, str]:
    """枚举值精确匹配（不区分大小写）"""
    if obs_val is None:
        return 0.0, ""
    if not isinstance(db_val, str):
        return 0.0, f"{field_name}: DB 值非字符串，跳过"
    obs_lower = obs_val.strip().lower()
    db_lower = db_val.strip().lower()
    if obs_lower == db_lower:
        return weight, f"{field_name} 精确匹配: '{obs_val}' = '{db_val}'"
    # 部分包含（如 "vitreous" 匹配 "vitreous to pearly"）
    if obs_lower in db_lower:
        return weight * 0.7, f"{field_name} 部分匹配: '{obs_val}' ⊆ '{db_val}'"
    return 0.0, f"{field_name} 不匹配: '{obs_val}' ≠ '{db_val}'"


def _score_specific_gravity(obs: Observation, mineral: dict, weight: float) -> tuple[float, str]:
    """比重接近度打分"""
    if obs.specific_gravity is None:
        return 0.0, ""
    db_min = mineral.get("specific_gravity_min")  # DB 比重下限
    db_max = mineral.get("specific_gravity_max")  # DB 比重上限
    if db_min is None or db_max is None:
        return 0.0, ""
    db_mid = (db_min + db_max) / 2                # DB 比重中值
    if db_mid == 0:
        return 0.0, ""
    distance = abs(obs.specific_gravity - db_mid) / db_mid  # 归一化距离
    score = max(0.0, 1.0 - distance)              # 距离越近得分越高
    return score * weight, f"比重: obs={obs.specific_gravity:.2f}, db_range=[{db_min:.2f}, {db_max:.2f}], 距离={distance:.3f}"


def _score_set_overlap(obs_vals: list[str] | None, db_vals: list[str], field_name: str, weight: float) -> tuple[float, str]:
    """集合重叠打分（颜色、晶习等）"""
    if not obs_vals:
        return 0.0, ""
    if not db_vals:
        return 0.0, ""

    obs_set = {v.strip().lower() for v in obs_vals}                       # 用户输入集合（小写）
    db_set = {v.strip().lower() for v in db_vals} if isinstance(db_vals, list) else {db_vals.strip().lower()}  # DB 集合
    intersection = obs_set & db_set              # 交集
    if not intersection:
        return 0.0, f"{field_name}: 无交集 obs={obs_set}, db={db_set}"

    # 取交集大小/观测集大小（用户看到的颜色在 DB 中出现就算分）
    score = len(intersection) / len(obs_set)
    return score * weight, f"{field_name}: 交集 {intersection} ({len(intersection)}/{len(obs_set)})"


def _score_key_identifiers(obs: Observation, mineral: dict, weight: float) -> tuple[float, str]:
    """关键鉴定特征 token 匹配 — 基于 key_identifiers"""
    key_ids = mineral.get("key_identifiers", [])
    if not key_ids:
        return 0.0, ""

    if obs.hardness is None:
        return 0.0, ""

    # 匹配硬度相关关键特征
    matched_tokens = []
    h = int(obs.hardness)
    for ki in key_ids:
        if f"硬度{h}" in ki or f"硬度 {h}" in ki:
            matched_tokens.append(ki)

    score = min(1.0, len(matched_tokens) * 0.3)
    detail = f"关键特征命中: {matched_tokens}" if matched_tokens else "关键特征无命中"
    return score * weight, detail


# ---- 主过滤器 ----

class PhysicalFilter:
    """基于物理性质的矿物匹配过滤器

    Parameters
    ----------
    collection : pymongo Collection | None
        矿物集合，默认使用 get_collection("minerals")
    weights : dict | None
        各维度权重，默认使用 DEFAULT_WEIGHTS
    """

    def __init__(self, collection=None, weights: dict[str, float] | None = None):
        self.collection = collection if collection is not None else get_collection("minerals")  # MongoDB 集合
        self.weights = weights if weights is not None else DEFAULT_WEIGHTS                      # 各维度权重

    def match(self, obs: Observation, top_k: int = 10) -> list[MatchResult]:
        """对观测性质匹配全部矿物，返回 Top-K

        边界处理:
        - 空数据库返回空列表
        - top_k 范围限制为 1-100
        - 无匹配项返回空列表（而非报错）
        """
        # 边界处理：top_k 范围
        top_k = max(1, min(100, top_k))

        # 模块级缓存 — 矿物数据静态，避免每次调用全量加载
        global _mineral_cache
        if _mineral_cache is None:
            _mineral_cache = list(self.collection.find())
        minerals = _mineral_cache
        if not minerals:
            return []

        results = []                              # 打分结果列表
        for m in minerals:
            result = self._match_single(obs, m)   # 单矿物打分
            if result.score > 0:
                results.append(result)

        results.sort(key=lambda r: r.score, reverse=True)  # 按得分降序排序
        return results[:top_k]

    def _match_single(self, obs: Observation, mineral: dict) -> MatchResult:
        """对单个矿物打分"""
        total = 0.0              # 总分
        matched_fields = []      # 命中的维度名列表
        details = {}             # 每个维度的打分说明

        w = self.weights         # 权重字典简写

        # 硬度（支持精确值 + 范围两种输入）
        score, detail = _score_hardness(obs, mineral, w.get("hardness", 0.20))
        if score > 0:
            total += score
            matched_fields.append("hardness")
        if detail:
            details["hardness"] = detail

        # 条痕
        score, detail = _score_exact_match(obs.streak, mineral.get("streak", ""), "streak", w.get("streak", 0.15))
        if score > 0:
            total += score
            matched_fields.append("streak")
        if detail:
            details["streak"] = detail

        # 光泽
        score, detail = _score_exact_match(obs.luster, mineral.get("luster", ""), "luster", w.get("luster", 0.15))
        if score > 0:
            total += score
            matched_fields.append("luster")
        if detail:
            details["luster"] = detail

        # 晶系
        score, detail = _score_exact_match(obs.crystal_system, mineral.get("crystal_system", ""), "crystal_system", w.get("crystal_system", 0.15))
        if score > 0:
            total += score
            matched_fields.append("crystal_system")
        if detail:
            details["crystal_system"] = detail

        # 比重
        score, detail = _score_specific_gravity(obs, mineral, w.get("specific_gravity", 0.10))
        if score > 0:
            total += score
            matched_fields.append("specific_gravity")
        if detail:
            details["specific_gravity"] = detail

        # 颜色
        score, detail = _score_set_overlap(obs.color, mineral.get("color_typical", []), "color", w.get("color", 0.10))
        if score > 0:
            total += score
            matched_fields.append("color")
        if detail:
            details["color"] = detail

        # 晶习
        score, detail = _score_set_overlap(obs.crystal_habit, mineral.get("crystal_habit", []), "crystal_habit", w.get("crystal_habit", 0.05))
        if score > 0:
            total += score
            matched_fields.append("crystal_habit")
        if detail:
            details["crystal_habit"] = detail

        # 关键鉴定特征
        score, detail = _score_key_identifiers(obs, mineral, w.get("key_identifiers", 0.10))
        if score > 0:
            total += score
            matched_fields.append("key_identifiers")
        if detail:
            details["key_identifiers"] = detail

        return MatchResult(
            name_zh=mineral.get("name_zh", ""),
            name_en=mineral.get("name_en", ""),
            score=round(total, 4),
            matched_fields=matched_fields,
            details=details,
        )


# ---- 便捷函数 ----

def filter_by_properties(
    hardness: float | None = None,
    hardness_range: tuple[float, float] | None = None,
    streak: str | None = None,
    luster: str | None = None,
    cleavage: str | None = None,
    fracture: str | None = None,
    specific_gravity: float | None = None,
    crystal_system: str | None = None,
    crystal_habit: list[str] | None = None,
    color: list[str] | None = None,
    top_k: int = 10,
) -> list[MatchResult]:
    """便捷函数：一句话调用规则引擎过滤

    Example
    -------
    >>> results = filter_by_properties(hardness=7.0, streak="white", luster="vitreous")
    """
    obs = Observation(
        hardness=hardness,
        hardness_range=hardness_range,
        streak=streak,
        luster=luster,
        cleavage=cleavage,
        fracture=fracture,
        specific_gravity=specific_gravity,
        crystal_system=crystal_system,
        crystal_habit=crystal_habit,
        color=color,
    )
    f = PhysicalFilter()
    return f.match(obs, top_k=top_k)
