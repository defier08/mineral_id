"""矿物数据校验 — 对 MongoDB minerals 集合逐条检查

用法:
    python -m db.validate_minerals           # 校验全部
    python -m db.validate_minerals --verbose # 显示逐条详情

校验规则 (V-001 ~ V-009):
    V-001  硬度在 0-10 范围                  ERROR
    V-002  hardness_min <= hardness_max       ERROR
    V-003  mineral_class 枚举合法             ERROR
    V-004  crystal_system 枚举合法            WARNING
    V-005  必填字段非空                       ERROR
    V-006  比重为正数                         WARNING
    V-007  name_en 唯一                       ERROR
    V-008  provenance 字段存在                INFO
    V-009  visual_prompt_en 存在              INFO
"""

from dataclasses import dataclass, field
from enum import Enum
from db.connection import get_collection


class Severity(Enum):
    ERROR = "[ERROR]"
    WARNING = "[WARN] "
    INFO = "[INFO] "


@dataclass
class ValidationResult:
    mineral: str
    rule_id: str
    severity: Severity
    message: str


# ---- 合法枚举值 ----

VALID_MINERAL_CLASSES = {
    "silicate", "carbonate", "oxide", "sulfide", "sulfate",
    "phosphate", "halide", "native_element", "borate",
    "tungstate", "molybdate", "arsenate", "vanadate", "hydroxide",
}

VALID_CRYSTAL_SYSTEMS = {
    "triclinic", "monoclinic", "orthorhombic", "tetragonal",
    "trigonal", "hexagonal", "isometric (cubic)", "isometric",
    "cubic", "amorphous",
}

REQUIRED_FIELDS = [
    "name_zh", "name_en", "formula", "mineral_class",
    "hardness_min", "hardness_max", "streak", "luster",
]


# ---- 校验函数 ----

def validate_one(mineral: dict) -> list[ValidationResult]:
    """校验单条矿物记录"""
    results = []
    name = mineral.get("name_zh", mineral.get("name_en", "UNKNOWN"))

    # V-001: 硬度在 0-10
    hmin = mineral.get("hardness_min")
    hmax = mineral.get("hardness_max")
    if hmin is not None and (hmin < 0 or hmin > 10):
        results.append(ValidationResult(
            name, "V-001", Severity.ERROR,
            f"hardness_min={hmin} 超出 0-10 范围"
        ))
    if hmax is not None and (hmax < 0 or hmax > 10):
        results.append(ValidationResult(
            name, "V-001", Severity.ERROR,
            f"hardness_max={hmax} 超出 0-10 范围"
        ))

    # V-002: hardness_min <= hardness_max
    if hmin is not None and hmax is not None and hmin > hmax:
        results.append(ValidationResult(
            name, "V-002", Severity.ERROR,
            f"hardness_min({hmin}) > hardness_max({hmax})"
        ))

    # V-003: mineral_class 枚举
    mc = mineral.get("mineral_class", "").lower()
    if mc and mc not in VALID_MINERAL_CLASSES:
        results.append(ValidationResult(
            name, "V-003", Severity.ERROR,
            f"mineral_class='{mineral.get('mineral_class')}' 不在合法枚举中"
        ))

    # V-004: crystal_system 枚举
    cs = mineral.get("crystal_system", "").lower()
    if cs and cs not in VALID_CRYSTAL_SYSTEMS:
        results.append(ValidationResult(
            name, "V-004", Severity.WARNING,
            f"crystal_system='{mineral.get('crystal_system')}' 不在已知枚举中"
        ))

    # V-005: 必填字段
    for field in REQUIRED_FIELDS:
        val = mineral.get(field)
        if val is None or val == "":
            results.append(ValidationResult(
                name, "V-005", Severity.ERROR,
                f"必填字段 '{field}' 缺失或为空"
            ))

    # V-006: 比重为正数
    sgmin = mineral.get("specific_gravity_min")
    sgmax = mineral.get("specific_gravity_max")
    if sgmin is not None and sgmin <= 0:
        results.append(ValidationResult(
            name, "V-006", Severity.WARNING,
            f"specific_gravity_min={sgmin} 非正数"
        ))
    if sgmax is not None and sgmax <= 0:
        results.append(ValidationResult(
            name, "V-006", Severity.WARNING,
            f"specific_gravity_max={sgmax} 非正数"
        ))

    # V-008: provenance 存在
    if not mineral.get("provenance"):
        results.append(ValidationResult(
            name, "V-008", Severity.INFO,
            "缺少 provenance 来源标注"
        ))

    # V-009: visual_prompt_en 存在
    if not mineral.get("visual_prompt_en"):
        results.append(ValidationResult(
            name, "V-009", Severity.INFO,
            "缺少 visual_prompt_en（视觉通道文本编码所需）"
        ))

    return results


def validate_all(collection=None) -> list[ValidationResult]:
    """校验集合中全部矿物"""
    if collection is None:
        collection = get_collection("minerals")

    all_results = []
    names_seen = set()
    duplicates = set()

    for mineral in collection.find():
        # V-007: name_en 唯一性
        name_en = mineral.get("name_en", "")
        if name_en in names_seen:
            duplicates.add(name_en)
        else:
            names_seen.add(name_en)

        all_results.extend(validate_one(mineral))

    # 报告 V-007 重复
    for dup in duplicates:
        all_results.append(ValidationResult(
            dup, "V-007", Severity.ERROR,
            f"name_en='{dup}' 重复出现"
        ))

    return all_results


# ---- 输出 ----

def print_report(results: list[ValidationResult], verbose: bool = False) -> int:
    """打印校验报告，返回 error 数量"""
    # 按矿物分组
    by_mineral: dict[str, list[ValidationResult]] = {}
    for r in results:
        by_mineral.setdefault(r.mineral, []).append(r)

    if not results:
        print("[OK] 全部通过，无问题！")
        return 0

    # 按严重程度统计
    errors = [r for r in results if r.severity == Severity.ERROR]
    warnings = [r for r in results if r.severity == Severity.WARNING]
    infos = [r for r in results if r.severity == Severity.INFO]

    # 表头
    total_minerals = len(by_mineral)
    mins_with_errors = len({r.mineral for r in errors})
    print(f"校验完成: {total_minerals} 种矿物")
    print(f"  {Severity.ERROR.value}: {len(errors)} 条 ({mins_with_errors} 种矿物)")
    print(f"  {Severity.WARNING.value}: {len(warnings)} 条")
    print(f"  {Severity.INFO.value}: {len(infos)} 条")

    # 详细输出
    if verbose or errors:
        print()
        issues_by_severity = errors + warnings + infos
        for r in issues_by_severity:
            print(f"  {r.severity.value} [{r.rule_id}] {r.mineral}: {r.message}")

    return len(errors)


if __name__ == "__main__":
    import sys
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    col = get_collection("minerals")
    results = validate_all(col)
    error_count = print_report(results, verbose=verbose)
    sys.exit(min(error_count, 1))
