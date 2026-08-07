"""
parse_rruff_ima.py — 解析 RRUFF IMA 数据库，导出结构化 CSV

数据源:
  - mineral_data.js       — 矿物名称 + 化学式 + 晶体系统 + IMA 状态 (~5.2 MB)
  - master_tag_data.js    — 结构组分类标签 (~57 KB)

输出: work/rruff_ima_minerals.csv

字段:
  ima_id, name, ima_chemistry, rruff_chemistry, crystal_system,
  structural_group, ima_status, country, year, elements
"""

import csv
import re
import urllib.request
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "work"
OUT_DIR.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def parse_mineral_data(js: str) -> dict[str, dict]:
    """解析 mineral_data.js，提取每个矿物的结构化字段

    格式: mineral_data_array['HASH'] = 'F0||F1||F2||...||F27';
    """
    # 用正则匹配: mineral_data_array['KEY'] = 'VALUE';
    pattern = re.compile(r"mineral_data_array\['([^']+)'\]\s*=\s*'([^']*)';\s*")
    records = {}
    for m in pattern.finditer(js):
        key = m.group(1)
        value = m.group(2)
        fields = value.split("||")
        # 空字段直接合并，所以每行字段数不同，负索引取末尾才可靠：
        #   F0=full_name, F1=display_name, F2=rruff_chem_html, F3=ima_chem_html
        #   F7=elements, F8=tag_ids, F12=plain_rruff, F13=plain_ima
        #   F[-7]=ima_number, F[-6]=name, F[-5]=country, F[-4]=year, F[-2]=symbol, F[-1]=hash
        records[key] = {
            "ima_id": key,
            "name": fields[-6] if len(fields) >= 6 else fields[0],
            "symbol": fields[-2] if len(fields) >= 2 else "",
            "ima_chemistry": strip_html(fields[3]) if len(fields) > 3 else "",
            "rruff_chemistry": strip_html(fields[2]) if len(fields) > 2 else "",
            "elements": fields[7] if len(fields) > 7 else "",
            "tag_ids": fields[8] if len(fields) > 8 else "",
            "ima_number": fields[-7] if len(fields) >= 7 else "",
            "country": fields[-5] if len(fields) >= 5 else "",
            "year": fields[-4] if len(fields) >= 4 else "",
        }
    return records


def strip_html(s: str) -> str:
    """去掉 HTML 标签，转成纯文本化学式"""
    s = re.sub(r"<sup>[^<]*</sup>", "", s)  # 去掉上标标签
    s = re.sub(r"<sub>([^<]*)</sub>", r"\1", s)  # 下标内容保留但去标签
    s = re.sub(r"<[^>]+>", "", s)
    return s.strip()


def parse_master_tags(js: str) -> dict[int, dict]:
    """解析 master_tag_data.js，建立 tag_id → tag_info 映射

    格式: master_tag_data[ID] = "ID||Name||...||parent_id||sort_order";
    """
    pattern = re.compile(r"master_tag_data\[(\d+)\]\s*=\s*\"([^\"]*)\";")
    tags = {}
    for m in pattern.finditer(js):
        tag_id = int(m.group(1))
        fields = m.group(2).split("||")
        if len(fields) >= 8:
            try:
                tags[tag_id] = {
                    "id": tag_id,
                    "name": fields[1],
                    "parent_id": int(fields[6]) if fields[6] and fields[6].isdigit() else 0,
                    "sort": int(fields[7]) if fields[7] and fields[7].isdigit() else 0,
                }
            except (ValueError, IndexError):
                pass
    return tags


def build_tag_hierarchy(mineral_data: dict, tag_data: dict) -> dict:
    """将矿物数据与标签关联，推测结构组

    从 mineral_data 的 elements 字段匹配标签（基于化学元素 → 化学大类）
    从 tags 的层级树找到每个矿物的 structural_group
    """
    # 先构建标签树: parent_id → [children]
    children = {}
    for tid, tag in tag_data.items():
        pid = tag["parent_id"]
        children.setdefault(pid, []).append(tid)

    # 结构组根节点 ID = 1120 (Structural groups)
    # 矿物大类根节点 ID = 1059 (Mineral Groups)
    # 从标签树中获取所有结构组名
    struct_groups = {}
    for tid in children.get(1120, []):
        tag = tag_data[tid]
        struct_groups[tid] = tag["name"]

    # 元素 → 结构组 的映射（从 mineral_data 中提取，基于元素匹配）
    # 暂时用简单规则：从 mineral_data 的元素字段，看是否能匹配标签
    # 实际上 RRUFF 把每个矿物分配到了具体的 structural group tag

    # 尝试更简单的方法：检查 mineral_data 中是否直接包含结构组信息
    return {"struct_groups": struct_groups, "children": children}


def main():
    print("1. 下载 mineral_data.js ...")
    mineral_js = fetch("https://www.rruff.net/odr_rruff/uploads/IMA/mineral_data.js")
    print(f"   {len(mineral_js):,} chars")

    print("2. 下载 master_tag_data.js ...")
    tag_js = fetch("https://www.rruff.net/odr_rruff/uploads/IMA/master_tag_data.js")
    print(f"   {len(tag_js):,} chars")

    print("3. 解析矿物数据 ...")
    minerals = parse_mineral_data(mineral_js)
    print(f"   {len(minerals)} 个矿物")

    print("4. 解析标签 ...")
    tags = parse_master_tags(tag_js)
    print(f"   {len(tags)} 个标签")

    # 打印前10个矿物
    print("\n—— 前 10 个矿物 ——")
    for i, (kid, m) in enumerate(list(minerals.items())[:10]):
        print(f"  {m['name']:30s}  {m['ima_chemistry'][:50]:50s}  [{m['country']}] {m['year']}")

    # 统计
    countries = {}
    for m in minerals.values():
        c = m["country"] or "Unknown"
        countries[c] = countries.get(c, 0) + 1
    print(f"\n—— 国家分布 Top10 ——")
    for c, n in sorted(countries.items(), key=lambda x: -x[1])[:10]:
        print(f"  {c:30s} {n}")

    # 保存 CSV
    csv_path = OUT_DIR / "rruff_ima_minerals.csv"
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "ima_id", "name", "symbol", "ima_chemistry", "rruff_chemistry",
            "elements", "tag_ids", "ima_number", "country", "year",
        ])
        writer.writeheader()
        for m in minerals.values():
            writer.writerow(m)
    print(f"\n已保存: {csv_path} ({len(minerals)} 条)")


if __name__ == "__main__":
    main()
