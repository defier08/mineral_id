"""
将 dedup CSV 中的重复图片复制到审核目录，不修改原始文件。

输入: dedup/dedup_md5_groups.csv + dedup/dedup_phash_groups.csv
输出: dedup/photos/{md5,phash}/{group_id}_{name}/
"""
import csv
import shutil
import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).parent.parent))
from common import read_csv_rows

DEDUP_DIR = Path(__file__).parent
PHOTOS_DIR = DEDUP_DIR / "photos"


def copy_group(category, gid, rows):
    """复制一个重复组到输出目录。"""
    mineral = rows[0]["name"]
    group_dir = PHOTOS_DIR / category / f"{gid}_{mineral}"
    group_dir.mkdir(parents=True, exist_ok=True)

    index_lines = [f"group: {gid}  size: {len(rows)}  mineral: {mineral}", ""]

    for r in rows:
        src = Path(r["filepath"])
        keep = r["keep"] == "✓"
        prefix = "✓_keep_" if keep else ""
        dst = group_dir / f"{prefix}{src.name}"

        shutil.copy2(src, dst)

        tag = "[KEEP]" if keep else "[DEL]"
        index_lines.append(
            f"  {tag} {r['rank']}  {r['source']:16s}  {r.get('file_size','?'):>8s}B  →  {dst.name}"
        )
        index_lines.append(f"       original: {r['filepath']}")

    index_lines.append("")
    index_lines.append(f"md5:  {rows[0].get('md5','')}")
    index_lines.append(f"phash: {rows[0].get('phash','')}")

    (group_dir / "_index.txt").write_text("\n".join(index_lines), encoding="utf-8")
    return len(rows)


def main():
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    total = 0
    for category, csv_name in [("md5", "dedup_md5_groups.csv"), ("phash", "dedup_phash_groups.csv")]:
        path = DEDUP_DIR / csv_name
        groups = defaultdict(list)
        for row in read_csv_rows(path):
            groups[row["group_id"]].append(row)
        groups = dict(groups)
        for gid, rows in groups.items():
            n = copy_group(category, gid, rows)
            total += n
        print(f"{csv_name}: {len(groups)} groups, {sum(len(v) for v in groups.values())} files  →  {PHOTOS_DIR / category}")

    print(f"\nDone. {total} files copied to {PHOTOS_DIR}")


if __name__ == "__main__":
    main()
