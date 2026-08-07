"""
compare_classify_v2.py — 双源分类对比（详细版）

数据源:
  1. RRUFF IMA (rruff_ima_minerals.csv + master_tag_data.js) — 结构组分类
  2. Mindat (minerals (2).txt) — 名称标准化

输出: 详细对比报告 + CSV
"""

import csv
import re
import urllib.request
from pathlib import Path
from collections import defaultdict
import pandas as pd

BASE = Path(r"D:\智能体\code\data_integration")
WORK = BASE / "work"
CLASSIFY_DIR = BASE / "classify_standard"
RRUFF_CSV = WORK / "rruff_ima_minerals.csv"
MINDAT_TXT = CLASSIFY_DIR / "minerals (2).txt"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# ============================================================
# 用户数据
# ============================================================
BIGLIB_DIR = r"D:\智能体\data\MineralDataSet\Minerals_2023"
df_biglib = pd.read_csv(Path(BIGLIB_DIR) / "minerals_full.csv")
biglib_names = set(df_biglib["en_name"].dropna().str.strip().str.lower())

name_counts = defaultdict(int)
for name in df_biglib["en_name"].dropna().str.strip():
    name_counts[name.lower()] += 1

# ============================================================
# RRUFF
# ============================================================
rruff = pd.read_csv(RRUFF_CSV, encoding="utf-8-sig")
rruff["name_lower"] = rruff["name"].str.lower().str.strip()

def parse_tag_ids(s):
    if pd.isna(s) or not str(s).strip():
        return []
    return [int(x) for x in str(s).strip().split()]

rruff["tag_id_list"] = rruff["tag_ids"].apply(parse_tag_ids)

tag_url = "https://www.rruff.net/odr_rruff/uploads/IMA/master_tag_data.js"
req = urllib.request.Request(tag_url, headers=HEADERS)
tag_js = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

tag_data = {}
pattern = re.compile(r"master_tag_data\[(\d+)\]\s*=\s*\"([^\"]*)\";")
for m in pattern.finditer(tag_js):
    tid = int(m.group(1))
    fields = m.group(2).split("||")
    if len(fields) >= 8:
        tag_data[tid] = {"id": tid, "name": fields[1],
                         "parent_id": int(fields[6]) if fields[6] and fields[6].isdigit() else 0}

def resolve_structural_group(tag_id_list):
    struct_group = None
    ima_status = None
    for tid in tag_id_list:
        if tid not in tag_data:
            continue
        tag = tag_data[tid]
        if tag["parent_id"] == 1028:
            ima_status = tag["name"]
        elif tag["parent_id"] == 1120:
            struct_group = tag["name"]
    return struct_group, ima_status

for idx, row in rruff.iterrows():
    sg, st = resolve_structural_group(row["tag_id_list"])
    rruff.at[idx, "structural_group"] = sg
    rruff.at[idx, "ima_status_text"] = st

# ============================================================
# Mindat
# ============================================================
mindat_canonical = {}
mindat_chemistry = {}
mindat_variety = {}

with open(MINDAT_TXT, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        match = re.match(r'"?([^"(]+)"?\s*\(/\):\s*(.*)', line)
        if not match:
            continue
        name = match.group(1).strip().strip('"')
        value = match.group(2).strip()
        name_lower = name.lower()
        if value.startswith("= "):
            mindat_canonical[name_lower] = value[2:].strip()
        elif value.startswith("var. of "):
            mindat_variety[name_lower] = value[8:].strip()
        else:
            mindat_chemistry[name_lower] = value

def mindat_resolve(name_lower):
    if name_lower in mindat_canonical:
        return mindat_canonical[name_lower].lower()
    if name_lower in mindat_chemistry:
        return name_lower
    if name_lower in mindat_variety:
        return mindat_variety[name_lower].lower()
    return None

# ============================================================
# 双源对比
# ============================================================
target_names = {n for n, c in name_counts.items() if c >= 50}
results = []

for name_lower in sorted(target_names, key=lambda n: -name_counts[n]):
    count = name_counts[name_lower]

    # RRUFF
    rruff_row = rruff[rruff["name_lower"] == name_lower]
    rruff_match = len(rruff_row) > 0
    if rruff_match:
        r = rruff_row.iloc[0]
        rruff_sg = r["structural_group"]
        rruff_status = r["ima_status_text"]
        rruff_chem = r["ima_chemistry"]
        rruff_country = r["country"]
        rruff_year = r["year"]
    else:
        rruff_sg = rruff_status = rruff_chem = rruff_country = rruff_year = None

    # Mindat
    mindat_resolved = mindat_resolve(name_lower)
    mindat_match = mindat_resolved is not None
    mindat_chem = mindat_chemistry.get(name_lower)
    mindat_is_variety = name_lower in mindat_variety
    mindat_is_alias = name_lower in mindat_canonical
    mindat_resolve_type = None
    if mindat_is_variety:
        mindat_resolve_type = "变种"
    elif mindat_is_alias:
        mindat_resolve_type = "别名"
    elif name_lower in mindat_chemistry:
        mindat_resolve_type = "标准种"

    # Mindat 追溯后的化学式
    if not mindat_chem and mindat_resolved:
        mindat_chem = mindat_chemistry.get(mindat_resolved)

    results.append({
        "name": name_lower,
        "count": count,
        "rruff_match": rruff_match,
        "rruff_sg": rruff_sg,
        "rruff_status": rruff_status,
        "rruff_chem": rruff_chem,
        "rruff_country": rruff_country,
        "rruff_year": rruff_year,
        "mindat_match": mindat_match,
        "mindat_resolved": mindat_resolved,
        "mindat_resolve_type": mindat_resolve_type,
        "mindat_chem": mindat_chem,
    })

df = pd.DataFrame(results)

# ============================================================
# 打印详细报告
# ============================================================
n_total = len(df)
n_rruff = df["rruff_match"].sum()
n_mindat = df["mindat_match"].sum()
n_both = (df["rruff_match"] & df["mindat_match"]).sum()
n_neither = ((~df["rruff_match"]) & (~df["mindat_match"])).sum()
n_rruff_only = n_rruff - n_both
n_mindat_only = n_mindat - n_both

print(f"{'='*90}")
print(f"  双源分类对比报告（详细版）")
print(f"{'='*90}")
print(f"\n  目标矿物种: {n_total}（biglib 中 ≥50 张图片）")
print(f"  总图片数:   {sum(name_counts[n] for n in target_names):,}")

print(f"\n{'─'*90}")
print(f"  一、匹配概览")
print(f"{'─'*90}")
print(f"  {'数据源':20s} {'命中':>5s}  {'命中率':>8s}  {'说明'}")
print(f"  {'─'*20} {'─'*5} {'─'*8}  {'─'*40}")
print(f"  {'RRUFF IMA':20s} {n_rruff:>5d}  {n_rruff/n_total*100:>7.1f}%  只认 IMA 标准矿物种名（~6,500 种）")
print(f"  {'Mindat':20s} {n_mindat:>5d}  {n_mindat/n_total*100:>7.1f}%  含别名+变种+拼写变体（~36,500 条）")
print(f"  {'双源同时':20s} {n_both:>5d}  {n_both/n_total*100:>7.1f}%")
print(f"  {'仅 RRUFF':20s} {n_rruff_only:>5d}")
print(f"  {'仅 Mindat':20s} {n_mindat_only:>5d}")
print(f"  {'双源均无':20s} {n_neither:>5d}")

# ── 二、RRUFF 结构组详细分布 ──
print(f"\n{'─'*90}")
print(f"  二、RRUFF 结构组分类（{df['rruff_sg'].notna().sum()} / {n_rruff} 个命中矿物有结构组）")
print(f"{'─'*90}")

sg_groups = defaultdict(list)
for _, row in df[df["rruff_sg"].notna()].iterrows():
    sg_groups[row["rruff_sg"]].append((row["name"], int(row["count"])))

# 按每组总图片数排序
sg_sorted = sorted(sg_groups.items(), key=lambda x: -sum(c for _, c in x[1]))

for sg, minerals in sg_sorted:
    total_img = sum(c for _, c in minerals)
    mineral_str = ", ".join(f"{n}({c})" for n, c in minerals)
    print(f"  【{sg}】 {len(minerals)} 种, {total_img} 张")
    print(f"    {mineral_str}")

# ── 无结构组的 RRUFF 命中 ──
no_sg = df[df["rruff_match"] & df["rruff_sg"].isna()]
if len(no_sg) > 0:
    print(f"\n  RRUFF 命中但无结构组: {len(no_sg)} 种")
    for _, row in no_sg.iterrows():
        print(f"    {row['name']:30s} IMA状态={row['rruff_status']}")

# ── 三、Mindat 分类详情 ──
print(f"\n{'─'*90}")
print(f"  三、Mindat 名称标准化详情")
print(f"{'─'*90}")

mindat_types = df["mindat_resolve_type"].value_counts()
for t, n in mindat_types.items():
    print(f"  {t}: {n} 种")

# ── 四、仅 Mindat 命中（20 种）──
md_only = df[(~df["rruff_match"]) & df["mindat_match"]].sort_values("count", ascending=False)
print(f"\n{'─'*90}")
print(f"  四、仅 Mindat 命中的矿物种（{len(md_only)} 种）—— RRUFF 不认识的名字")
print(f"{'─'*90}")
for _, row in md_only.iterrows():
    tag = f"[{row['mindat_resolve_type']}]" if row['mindat_resolve_type'] else ""
    print(f"  {row['name']:25s} → {row['mindat_resolved'] or '?':30s} {tag:8s}  {int(row['count']):>6} 张")

# ── 五、仅 RRUFF 命中（2 种）──
rf_only = df[df["rruff_match"] & (~df["mindat_match"])].sort_values("count", ascending=False)
print(f"\n{'─'*90}")
print(f"  五、仅 RRUFF 命中的矿物种（{len(rf_only)} 种）—— Mindat 也不认识")
print(f"{'─'*90}")
for _, row in rf_only.iterrows():
    print(f"  {row['name']:25s}  RRUFF结构组={row['rruff_sg'] or '-':25s}  {int(row['count']):>6} 张")

# ── 六、双源均未命中（18 种）──
neither = df[(~df["rruff_match"]) & (~df["mindat_match"])].sort_values("count", ascending=False)
print(f"\n{'─'*90}")
print(f"  六、双源均未命中的矿物种（{len(neither)} 种）—— 变种/旧名/拼写/非矿物")
print(f"{'─'*90}")
for _, row in neither.iterrows():
    print(f"  {row['name']:25s}  {int(row['count']):>6} 张")

# ── 七、名称不一致的（双源都命中但叫法不同）──
mismatch = df[df["rruff_match"] & df["mindat_match"]]
mismatch = mismatch[mismatch["name"] != mismatch["mindat_resolved"]]
print(f"\n{'─'*90}")
print(f"  七、双源名称不一致（{len(mismatch)} 种）—— Mindat 认为标准名不同")
print(f"{'─'*90}")
for _, row in mismatch.iterrows():
    print(f"  biglib/RRUFF: {row['name']:25s}  Mindat标准名: {row['mindat_resolved']:30s}  {int(row['count']):>6} 张")

# ── 八、IMA 状态分布 ──
print(f"\n{'─'*90}")
print(f"  八、RRUFF IMA 状态分布")
print(f"{'─'*90}")
status_dist = df["rruff_status"].value_counts(dropna=False)
for st, n in status_dist.items():
    label = st if pd.notna(st) else "未匹配到 RRUFF"
    print(f"  {label:30s} {n:>4} 种")

# ── 九、按 IMA 批准年份 ──
print(f"\n{'─'*90}")
print(f"  九、RRUFF 命中矿物的发现年份分布")
print(f"{'─'*90}")
years = df[df["rruff_year"].notna()]["rruff_year"]
years_int = pd.to_numeric(years, errors="coerce").dropna().astype(int)
if len(years_int) > 0:
    print(f"  最早: {years_int.min()}  最晚: {years_int.max()}  中位: {int(years_int.median())}")

# ── 十、完整列表 ──
print(f"\n{'─'*90}")
print(f"  十、全部 {n_total} 种矿物逐条明细")
print(f"{'─'*90}")
print(f"  {'#':>3s}  {'名称':25s}  {'图片':>6s}  {'RRUFF':5s}  {'结构组':30s}  {'Mindat':5s}  {'Mindat解析为':25s}")
print(f"  {'─'*3}  {'─'*25}  {'─'*6}  {'─'*5}  {'─'*30}  {'─'*5}  {'─'*25}")
for i, (_, row) in enumerate(df.iterrows(), 1):
    rruff_hit = "Y" if row["rruff_match"] else "N"
    md_hit = "Y" if row["mindat_match"] else "N"
    sg = (row["rruff_sg"] or "-")[:30]
    resolved = (row["mindat_resolved"] or "-")[:25]
    print(f"  {i:>3d}  {row['name']:25s}  {int(row['count']):>6d}  {rruff_hit:5s}  {sg:30s}  {md_hit:5s}  {resolved:25s}")

# ============================================================
# 保存
# ============================================================
out_path = CLASSIFY_DIR / "classify_compare_result.csv"
df.to_csv(out_path, index=False, encoding="utf-8-sig")
print(f"\n  完整 CSV: {out_path}")
