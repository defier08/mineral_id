"""
对比 photos 与 photos_reviewed，找出用户删除的文件，
输出待移除的原始文件路径列表。

输入: dedup/photos/ (完整) vs dedup/photos_reviewed/ (用户删后)
输出: dedup/files_to_remove.txt (每行一个原始路径)
"""
from pathlib import Path

DEDUP_DIR = Path(__file__).parent
REF = DEDUP_DIR / "photos"
MANUAL = DEDUP_DIR / "photos_reviewed"
OUT = DEDUP_DIR / "files_to_remove.txt"


def parse_index(index_path):
    """解析 _index.txt，返回 {copied_name: original_path}。"""
    mapping = {}
    lines = index_path.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        # 找 "→  filename" 行
        if "→  " in line:
            fname = line.split("→  ")[-1].strip()
            # 下一行是 "       original: ..."
            if i + 1 < len(lines) and "original:" in lines[i + 1]:
                orig = lines[i + 1].split("original: ", 1)[-1].strip()
                mapping[fname] = orig
    return mapping


def main():
    total = 0

    with open(OUT, "w", encoding="utf-8") as out:
        for category in ["md5", "phash"]:
            ref_cat = REF / category
            if not ref_cat.exists():
                continue

            for group_dir in sorted(ref_cat.iterdir()):
                if not group_dir.is_dir():
                    continue

                # 解析完整副本的 index
                index_path = group_dir / "_index.txt"
                if not index_path.exists():
                    continue
                name_to_orig = parse_index(index_path)

                # 用户手动删后的目录
                manual_dir = MANUAL / category / group_dir.name
                manual_files = set()
                if manual_dir.exists():
                    manual_files = {
                        f.name for f in manual_dir.iterdir()
                        if f.is_file() and f.name != "_index.txt"
                    }

                # 被删的文件 = 完整有、手动无
                for fname, orig in name_to_orig.items():
                    if fname not in manual_files:
                        out.write(f"{orig}\n")
                        total += 1

    print(f"待移除: {total} 个原始文件")
    print(f"列表:   {OUT}")


if __name__ == "__main__":
    main()
