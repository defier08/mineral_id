"""
compare_classify.py — 双源分类对比

数据源:
  1. RRUFF IMA (rruff_ima_minerals.csv + master_tag_data.js) — 结构组分类
  2. Mindat (minerals (2).txt) — 名称标准化

用户数据: explore_biglib.ipynb 中的三源合并矿物列表 (>100 张的矿物种)
"""

import csv
import re
import urllib.request
from pathlib import Path
from collections import defaultdict

# ============================================================
# 路径
# ============================================================
BASE = Path(r"D:\智能体\code\data_integration")
WORK = BASE / "work"
CLASSIFY_DIR = BASE / "classify_standard"

RRUFF_CSV = WORK / "rruff_ima_minerals.csv"
MINDAT_TXT = CLASSIFY_DIR / "minerals (2).txt"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# ============================================================
# 用户矿物数据 — 从 notebook 合并结果提取 >100 张的矿物种
# （直接读取 rruff_ima_minerals.csv 里的 name 做对照）
# 实际对比时用 biglib 的 en_name 统计
# ============================================================

# —— 为了完整对比，先加载 explore_biglib 中的数据 ——
# df_stat 是 biglib en_name → count，我们直接造一个简化版
import pandas as pd

BIGLIB_DIR = r"D:\智能体\data\MineralDataSet\Minerals_2023"
biglib_csv = Path(BIGLIB_DIR) / "minerals_full.csv"
df_biglib = pd.read_csv(biglib_csv)
biglib_names = set(df_biglib["en_name"].dropna().str.strip().str.lower())
biglib_name_counts = df_biglib["en_name"].dropna().str.strip().str.lower().value_counts().to_dict()

print(f"Biglib 唯一 en_name: {len(biglib_names)}")
print(f"Biglib 总记录数: {len(df_biglib)}")

# ============================================================
# 1. 加载 RRUFF IMA 数据
# ============================================================
print("\n=== 1. 加载 RRUFF IMA 数据 ===")
rruff = pd.read_csv(RRUFF_CSV, encoding="utf-8-sig")
rruff["name_lower"] = rruff["name"].str.lower().str.strip()
print(f"RRUFF 矿物种: {len(rruff)}")

# — 解析 tag_ids —
# tag_ids 是空格分隔的ID字符串，如 "1113 1028 1092 1780 990 1120 1059 "
def parse_tag_ids(s):
    if pd.isna(s) or not str(s).strip():
        return []
    return [int(x) for x in str(s).strip().split()]

rruff["tag_id_list"] = rruff["tag_ids"].apply(parse_tag_ids)

# — 拉取 master_tag_data.js 并构建 tag_id → name 映射 —
print("  拉取 master_tag_data.js ...")
try:
    tag_url = "https://www.rruff.net/odr_rruff/uploads/IMA/master_tag_data.js"
    req = urllib.request.Request(tag_url, headers=HEADERS)
    tag_js = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    print(f"  获取成功: {len(tag_js):,} chars")
except Exception as e:
    print(f"  ⚠ 在线拉取失败: {e}")
    print("  尝试使用本地缓存...")
    tag_js = None

tag_data = {}
if tag_js:
    pattern = re.compile(r"master_tag_data\[(\d+)\]\s*=\s*\"([^\"]*)\";")
    for m in pattern.finditer(tag_js):
        tid = int(m.group(1))
        fields = m.group(2).split("||")
        if len(fields) >= 8:
            tag_data[tid] = {
                "id": tid,
                "name": fields[1],
                "parent_id": int(fields[6]) if fields[6] and fields[6].isdigit() else 0,
            }

print(f"  解析标签: {len(tag_data)} 个")

# 构建层级路径: tag_id → full path name
def build_path(tid, depth=0):
    """从 tag_id 向上追溯，返回完整路径"""
    if depth > 20 or tid not in tag_data:
        return []
    tag = tag_data[tid]
    parent_path = build_path(tag["parent_id"], depth + 1)
    return parent_path + [tag["name"]]

# 为每个 RRUFF 矿物解析结构组
def resolve_structural_group(tag_id_list):
    """从 tag_ids 列表中找出结构组和 IMA 状态"""
    struct_group = None
    ima_status = None

    for tid in tag_id_list:
        if tid not in tag_data:
            continue
        tag = tag_data[tid]
        parent_id = tag["parent_id"]

        if parent_id == 1028:
            ima_status = tag["name"]
        elif parent_id == 1120:
            struct_group = tag["name"]

    return struct_group, ima_status


rruff["structural_group"] = None
rruff["ima_status_text"] = None
for idx, row in rruff.iterrows():
    sg, st = resolve_structural_group(row["tag_id_list"])
    rruff.at[idx, "structural_group"] = sg
    rruff.at[idx, "ima_status_text"] = st

print(f"  解析到结构组的矿物种: {rruff['structural_group'].notna().sum()}")
print(f"  结构组种类数: {rruff['structural_group'].nunique()}")

# ============================================================
# 2. 加载 Mindat 数据
# ============================================================
print("\n=== 2. 加载 Mindat 数据 ===")
mindat_canonical = {}  # name_lower → canonical name
mindat_chemistry = {}  # name_lower → chemistry
mindat_variety = {}    # name_lower → parent mineral

with open(MINDAT_TXT, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue

        # 提取 name 和 value
        # 格式: "Name (/): value" 或 Name (/): value
        match = re.match(r'"?([^"(]+)"?\s*\(/\):\s*(.*)', line)
        if not match:
            continue

        name = match.group(1).strip().strip('"')
        value = match.group(2).strip()
        name_lower = name.lower()

        if value.startswith("= "):
            # 同义/别名
            canonical = value[2:].strip()
            mindat_canonical[name_lower] = canonical
        elif value.startswith("var. of "):
            # 变种
            parent = value[8:].strip()
            mindat_variety[name_lower] = parent
        else:
            # 标准矿物种，含化学式
            mindat_chemistry[name_lower] = value

print(f"  Mindat 标准矿物种: {len(mindat_chemistry)}")
print(f"  Mindat 别名: {len(mindat_canonical)}")
print(f"  Mindat 变种: {len(mindat_variety)}")


def mindat_resolve(name_lower):
    """将任意名称解析为标准矿物种名"""
    if name_lower in mindat_canonical:
        return mindat_canonical[name_lower].lower()
    if name_lower in mindat_chemistry:
        return name_lower
    if name_lower in mindat_variety:
        return mindat_variety[name_lower].lower()
    return None  # 无法解析


# ============================================================
# 3. 双源分类 + 对比
# ============================================================
print("\n=== 3. 双源分类对比 ===")

# 取 biglib 中样本 >= 50 的矿物种做对比（和 notebook 一致）
name_counts = defaultdict(int)
for name in df_biglib["en_name"].dropna().str.strip():
    name_counts[name.lower()] += 1

target_names = {n for n, c in name_counts.items() if c >= 50}
print(f"目标矿物种 (>=50张): {len(target_names)}")

results = []
for name_lower in sorted(target_names, key=lambda n: -name_counts[n]):
    count = name_counts[name_lower]

    # —— RRUFF 匹配 ——
    rruff_row = rruff[rruff["name_lower"] == name_lower]
    rruff_match = len(rruff_row) > 0
    rruff_sg = rruff_row.iloc[0]["structural_group"] if rruff_match else None
    rruff_status = rruff_row.iloc[0]["ima_status_text"] if rruff_match else None
    rruff_chem = rruff_row.iloc[0]["ima_chemistry"] if rruff_match else None

    # —— Mindat 匹配 ——
    mindat_resolved = mindat_resolve(name_lower)
    mindat_match = mindat_resolved is not None
    mindat_chem = None
    mindat_is_variety = False
    if name_lower in mindat_chemistry:
        mindat_chem = mindat_chemistry[name_lower]
    elif mindat_resolved and mindat_resolved in mindat_chemistry:
        mindat_chem = mindat_chemistry[mindat_resolved]
    elif mindat_resolved and mindat_resolved in mindat_variety:
        mindat_is_variety = True
        # 再追溯
        deeper = mindat_variety[mindat_resolved].lower()
        if deeper in mindat_chemistry:
            mindat_chem = mindat_chemistry[deeper]

    # —— 在 RRUFF 中搜索 mindat resolved name ——
    rruff_sg_via_mindat = None
    if mindat_resolved and mindat_resolved != name_lower:
        rr2 = rruff[rruff["name_lower"] == mindat_resolved]
        if len(rr2) > 0:
            rruff_sg_via_mindat = rr2.iloc[0]["structural_group"]

    results.append({
        "name": name_lower,
        "count": count,
        "rruff_match": rruff_match,
        "rruff_sg": rruff_sg,
        "rruff_status": rruff_status,
        "rruff_chem": rruff_chem,
        "mindat_match": mindat_match,
        "mindat_resolved": mindat_resolved,
        "mindat_chem": mindat_chem,
        "mindat_is_variety": mindat_is_variety,
        "rruff_sg_via_mindat": rruff_sg_via_mindat,
    })

# ============================================================
# 4. 输出对比报告
# ============================================================
print(f"\n{'='*80}")
print("双源分类对比报告")
print(f"{'='*80}")

df_results = pd.DataFrame(results)

# 统计
n_total = len(df_results)
n_rruff_hit = df_results["rruff_match"].sum()
n_mindat_hit = df_results["mindat_match"].sum()
n_both_hit = ((df_results["rruff_match"]) & (df_results["mindat_match"])).sum()
n_both_miss = ((~df_results["rruff_match"]) & (~df_results["mindat_match"])).sum()
n_rruff_only = n_rruff_hit - n_both_hit
n_mindat_only = n_mindat_hit - n_both_hit
n_have_sg = df_results["rruff_sg"].notna().sum()

print(f"\n目标矿物种 (>=50张): {n_total}")
print(f"\n--- 匹配统计 ---")
print(f"  RRUFF 命中:     {n_rruff_hit:>4} ({n_rruff_hit/n_total*100:.1f}%)")
print(f"  Mindat 命中:    {n_mindat_hit:>4} ({n_mindat_hit/n_total*100:.1f}%)")
print(f"  双源同时命中:   {n_both_hit:>4} ({n_both_hit/n_total*100:.1f}%)")
print(f"  仅 RRUFF 命中:  {n_rruff_only:>4}")
print(f"  仅 Mindat 命中: {n_mindat_only:>4}")
print(f"  双源均未命中:   {n_both_miss:>4}")
print(f"\n--- 分类统计 ---")
print(f"  RRUFF 有结构组: {n_have_sg} / {n_rruff_hit}")

# 结构组分布
print(f"\n--- RRUFF 结构组分布 (Top-20) ---")
sg_dist = df_results[df_results["rruff_sg"].notna()]["rruff_sg"].value_counts()
for sg, n in sg_dist.head(20).items():
    minerals = df_results[df_results["rruff_sg"] == sg]["name"].tolist()
    print(f"  {sg:40s} {n:>3} 种  ({', '.join(minerals[:5])}{'...' if len(minerals) > 5 else ''})")

# IMA 状态分布
print(f"\n--- RRUFF IMA 状态 ---")
status_dist = df_results["rruff_status"].value_counts(dropna=False)
for st, n in status_dist.items():
    label = st if pd.notna(st) else "(无状态/未匹配)"
    print(f"  {label}: {n}")

# 未命中矿物
print(f"\n--- 双源均未命中的矿物种 ({n_both_miss}) ---")
miss = df_results[(~df_results["rruff_match"]) & (~df_results["mindat_match"])]
for _, row in miss.iterrows():
    print(f"  {row['name']:30s} {int(row['count']):>6} 张")

# 仅 Mindat 命中的
if n_mindat_only > 0:
    print(f"\n--- 仅 Mindat 命中的矿物种 ({n_mindat_only}) ---")
    mindat_only = df_results[(~df_results["rruff_match"]) & (df_results["mindat_match"])]
    for _, row in mindat_only.iterrows():
        variety_tag = " [变种]" if row["mindat_is_variety"] else ""
        print(f"  {row['name']:30s} → {row['mindat_resolved'] or '?'}{variety_tag}")

# 名称不一致的
print(f"\n--- 两源名称不一致（需标准化）---")
name_mismatch = df_results[df_results["rruff_match"] & df_results["mindat_match"]]
name_mismatch = name_mismatch[name_mismatch["name"] != name_mismatch["mindat_resolved"]]
for _, row in name_mismatch.iterrows():
    print(f"  biglib: {row['name']:30s}  RRUFF: {row['name']:30s}  Mindat→ {row['mindat_resolved'] or '?'}")

# ============================================================
# 5. 保存完整结果
# ============================================================
out_path = CLASSIFY_DIR / "classify_compare_result.csv"
df_results.to_csv(out_path, index=False, encoding="utf-8-sig")
print(f"\n完整结果已保存: {out_path}")
