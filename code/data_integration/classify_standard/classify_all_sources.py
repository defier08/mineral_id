"""
classify_all_sources.py — 三源矿物分类（深度多轮处理）
"""
import pandas as pd
import re
from pathlib import Path
from collections import Counter

# ============================================================
# Load RRUFF + Mindat
# ============================================================
BASE = Path(r"D:\智能体\code\data_integration")
rruff = pd.read_csv(BASE / 'work/rruff_ima_minerals.csv', encoding='utf-8-sig')
rruff_names = set(rruff['name'].str.lower().str.strip())

rruff_lookup = {}
for _, r in rruff.iterrows():
    rruff_lookup[r['name'].lower().strip()] = {
        'chem': str(r['ima_chemistry']) if pd.notna(r['ima_chemistry']) else '',
        'country': str(r['country']) if pd.notna(r['country']) else '',
        'year': str(r['year']) if pd.notna(r['year']) else '',
    }

mindat_canonical = {}
mindat_chemistry = {}
mindat_variety = {}
with open(BASE / 'classify_standard/minerals (2).txt', 'r', encoding='utf-8') as f:
    for line in f:
        line = line.strip()
        if not line: continue
        m = re.match(r'"?([^"(]+)"?\s*\(/\):\s*(.*)', line)
        if not m: continue
        name = m.group(1).strip().strip('"')
        value = m.group(2).strip()
        nl = name.lower()
        if value.startswith('= '):
            mindat_canonical[nl] = value[2:].strip()
        elif value.startswith('var. of '):
            mindat_variety[nl] = value[8:].strip()
        else:
            mindat_chemistry[nl] = value

def mindat_resolve(nl):
    if nl in mindat_canonical: return mindat_canonical[nl].lower()
    if nl in mindat_chemistry: return nl
    if nl in mindat_variety: return mindat_variety[nl].lower()
    return None

# ============================================================
# Spelling fix table
# ============================================================
SPELLING_FIX = {
    'adamant': 'diamond', 'abrazite': 'gismondine',
    'nephritis': 'nephrite', 'cancrinit': 'cancrinite',
    'scheelit': 'scheelite', 'jamsonite': 'jamesonite',
    'elbait': 'elbaite', 'lellingite': 'loellingite',
    'martit': 'martite', 'atakamit': 'atacamite',
    'clinochlor': 'clinochlore', 'gearxutite': 'gearksutite',
    'vismuthin': 'bismuthinite', 'aikinit': 'aikinite',
    'epididymitis': 'epididymite', 'cozalite': 'cosalite',
    'chalcedony': 'quartz', 'analcim': 'analcime',
    'cobaltin': 'cobaltite', 'vesuvian': 'vesuvianite',
    'antimonit': 'stibnite', 'gadolinit': 'gadolinite',
    'lepidolit': 'lepidolite', 'nefelin': 'nepheline',
    'sodalit': 'sodalite', 'danburit': 'danburite',
}

# Mindat-covered varieties removed (amethyst/agate/carnelian/heliotrope/hyalite/lussatite/moldavite/manganophyllite/anomite/stilpnosiderite/kamacite)
VARIETY_SET = {
    'limonite', 'jasper', 'flint', 'chrysoprase', 'smoky quartz',
    'onyx', 'morion', 'rosterite', 'baikalit', 'mokhovik',
}

NON_MINERAL_SET = {'amber', 'lapis lazuli', 'credit', 'bitumen'}

def normalize_russian_ending(nl):
    if nl.endswith('it') and len(nl) > 4:
        c = nl + 'e'
        if c in rruff_names: return c
    if nl.endswith('in') and len(nl) > 4:
        c = nl + 'e'
        if c in rruff_names: return c
    return None

# ============================================================
# Load source data
# ============================================================
biglib = pd.read_csv(r'D:\智能体\data\MineralDataSet\Minerals_2023\minerals_full.csv')
s1 = biglib['en_name'].dropna().str.strip().str.lower()
s1 = s1[s1 != '']

s2_dir = Path(r'D:\智能体\data\MineralDataSet\Minerals Identification Dataset')
s2_names = []
if s2_dir.exists():
    for f in s2_dir.iterdir():
        if f.is_dir():
            for img in f.iterdir():
                if img.suffix.lower() in {'.jpg','.jpeg','.png','.webp','.bmp'}:
                    s2_names.append(f.name.lower())

s3_dir = Path(r'D:\智能体\data\MineralDataSet\矿物图片爬取\2024-5-23\picture')
s3_names = []
if s3_dir.exists():
    for f in s3_dir.iterdir():
        if f.is_dir():
            for img in f.iterdir():
                if img.suffix.lower() in {'.jpg','.jpeg','.png','.webp','.bmp'}:
                    s3_names.append(f.name.lower())

all_counts = Counter()
all_counts.update(s1)
all_counts.update(s2_names)
all_counts.update(s3_names)

s1_set = set(s1.unique())
s2_set = set(s2_names)
s3_set = set(s3_names)

# ============================================================
# Classify
# ============================================================
# Filter: only >=50 images
MIN_COUNT = 50
filtered_counts = {n: c for n, c in all_counts.items() if c >= MIN_COUNT}
print(f'Filtered (>= {MIN_COUNT}): {len(filtered_counts)} names, {sum(filtered_counts.values())} images')
print(f'Dropped: {len(all_counts) - len(filtered_counts)} names, {sum(all_counts.values()) - sum(filtered_counts.values())} images')
print()

results = []
for name, count in sorted(filtered_counts.items(), key=lambda x: -x[1]):
    nl = name.lower().strip()
    sources = []
    if nl in s1_set: sources.append('S1')
    if nl in s2_set: sources.append('S2')
    if nl in s3_set: sources.append('S3')

    cat = None
    detail = ''
    final_name = nl
    final_chem = ''

    # Pass 1: Direct RRUFF match
    if nl in rruff_names:
        cat = 'mineral_ima'
        detail = 'RRUFF'
        final_chem = rruff_lookup[nl]['chem']
    else:
        # Pass 2: Mindat resolve -> RRUFF
        md = mindat_resolve(nl)
        if md and md in rruff_names:
            cat = 'mineral_mindat'
            detail = f'Mindat->{md}'
            final_name = md
            final_chem = rruff_lookup[md]['chem']
        elif md and nl in mindat_variety:
            cat = 'variety'
            detail = f'变种->{md}'
            final_name = md
        elif md:
            cat = 'mineral_mindat_sp'
            detail = f'Mindat种->{md}'
            final_name = md
            final_chem = mindat_chemistry.get(md, '')
        elif nl in SPELLING_FIX:
            fixed = SPELLING_FIX[nl]
            if fixed in rruff_names:
                cat = 'mineral_spell'
                detail = f'修正->{fixed}'
                final_name = fixed
                final_chem = rruff_lookup[fixed]['chem']
            else:
                md2 = mindat_resolve(fixed)
                if md2 and md2 in rruff_names:
                    cat = 'mineral_spell'
                    detail = f'修正->{fixed}->{md2}'
                    final_name = md2
                    final_chem = rruff_lookup[md2]['chem']
                else:
                    cat = 'mineral_spell'
                    detail = f'修正->{fixed}(RRUFF无)'
                    final_name = fixed
        elif nl in VARIETY_SET:
            cat = 'variety'
            detail = '变种/混合物'
        elif nl in NON_MINERAL_SET:
            cat = 'non_mineral'
            detail = '非矿物'
        else:
            norm = normalize_russian_ending(nl)
            if norm:
                cat = 'mineral_spell'
                detail = f'词尾修正->{norm}'
                final_name = norm
                final_chem = rruff_lookup[norm]['chem']
            else:
                cat = 'unclassified'
                detail = '需人工'

    results.append({
        'name_original': name,
        'name_final': final_name,
        'count': count,
        'sources': '+'.join(sources),
        'category': cat,
        'detail': detail,
        'chemistry': final_chem,
    })

dr = pd.DataFrame(results)

# ============================================================
# Summary
# ============================================================
print(f'Total unique: {len(dr):,}')
print(f'Total images: {sum(all_counts.values()):,}')
print()

cat_order = [
    ('mineral_ima', 'RRUFF直接命中'),
    ('mineral_mindat', 'Mindat标准化命中'),
    ('mineral_mindat_sp', 'Mindat标准种(RRUFF未收录)'),
    ('mineral_spell', '拼写/词尾修正'),
    ('variety', '变种/混合物'),
    ('non_mineral', '非矿物'),
    ('unclassified', '未分类'),
]

total_min = 0
total_min_img = 0
for ck, cl in cat_order:
    sub = dr[dr['category'] == ck]
    if len(sub) == 0: continue
    is_min = ck.startswith('mineral_')
    tag = '[纯矿物]' if is_min else ''
    if is_min:
        total_min += len(sub)
        total_min_img += int(sub['count'].sum())
    print(f'  {cl:30s} {len(sub):>6,}  {int(sub["count"].sum()):>8,}  {tag}')

total_all = sum(filtered_counts.values())
print(f'  {"-"*55}')
print(f'  纯矿物合计: {total_min:,} 种  {total_min_img:,} 张  ({total_min_img/total_all*100:.1f}%)')

# Unclassified top 40
uncl = dr[dr['category'] == 'unclassified'].sort_values('count', ascending=False)
print(f'\n--- 未分类 Top-40 ({len(uncl)} total) ---')
for _, r in uncl.head(40).iterrows():
    print(f'  {r["name_original"]:35s} {int(r["count"]):>6,}  [{r["sources"]}]')

# Per-source stats
print(f'\n--- 按数据源 ---')
for label, sc in [('Minerals_2023','S1'), ('Minerals_Ident','S2'), ('Crawl_2024','S3')]:
    sub = dr[dr['sources'].str.contains(sc, na=False)]
    pure = sub[sub['category'].str.startswith('mineral_', na=False)]
    print(f'  {label:20s} {len(sub):>5,}种  {int(sub["count"].sum()):>7,}张  '
          f'纯矿物{len(pure):>5,}种({len(pure)/len(sub)*100:.1f}%)  '
          f'{int(pure["count"].sum()):>7,}张({int(pure["count"].sum())/int(sub["count"].sum())*100:.1f}%)')

# S2 S3 detail
for label, sc in [('S2 Minerals_Ident','S2'), ('S3 Crawl_2024','S3')]:
    sub = dr[dr['sources'].str.contains(sc, na=False)]
    print(f'\n--- {label} ({len(sub)} 种) ---')
    for _, r in sub.iterrows():
        print(f'  {r["name_original"]:30s} {int(r["count"]):>6,}  {r["category"]:20s} {r["detail"]}')

dr.to_csv(BASE / 'classify_standard/all_sources_classify_v2.csv', index=False, encoding='utf-8-sig')
print(f'\nSaved: classify_standard/all_sources_classify_v2.csv')
