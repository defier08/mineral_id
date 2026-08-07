"""
从三源目录创建去重后的干净副本，排除 files_to_remove.txt 中的文件。
不修改原始文件。

输入: dedup/files_to_remove.txt
输出: D:\智能体\data\MineralDataSet_clean\  (三源目录结构不变，仅排除重复文件)
"""
import shutil
from pathlib import Path

DEDUP_DIR = Path(__file__).parent
REMOVE_LIST = DEDUP_DIR / "files_to_remove.txt"
SRC_ROOTS = [
    Path(r"D:\智能体\data\MineralDataSet\Minerals_2023"),
    Path(r"D:\智能体\data\MineralDataSet\Minerals Identification Dataset"),
    Path(r"D:\智能体\data\MineralDataSet\矿物图片爬取\2024-5-23\picture"),
]
DST_ROOT = Path(r"D:\智能体\data\MineralDataSet_clean")


def main():
    # 读取待移除集合
    to_remove = set()
    with open(REMOVE_LIST, "r", encoding="utf-8") as f:
        for line in f:
            p = line.strip()
            if p:
                to_remove.add(Path(p).resolve())

    print(f"待移除: {len(to_remove)} 文件")

    # 遍历三源，复制非移除文件
    copied = 0
    skipped = 0
    for src_root in SRC_ROOTS:
        if not src_root.exists():
            print(f"  [SKIP] {src_root} 不存在")
            continue

        for src_file in src_root.rglob("*"):
            if not src_file.is_file():
                continue
            if src_file.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp"}:
                continue

            # 保持相对路径
            rel = src_file.relative_to(src_root.parent) if src_root.parent != src_root else src_file.relative_to(src_root)
            dst = DST_ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)

            if src_file.resolve() in to_remove:
                skipped += 1
            else:
                shutil.copy2(src_file, dst)
                copied += 1

            if (copied + skipped) % 5000 == 0:
                print(f"  进度: {copied + skipped:,}  (copied {copied:,}, skipped {skipped:,})")

    print(f"\n完成: copied {copied:,}  skipped {skipped:,}  →  {DST_ROOT}")


if __name__ == "__main__":
    main()
