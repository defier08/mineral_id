# -*- coding: utf-8 -*-
"""从大库抽取 Top-K 个样本量最多的类别，构建 train/val/test 数据集。

设计目标：以后换类别数只需改 --topk，不必改脚本或手工挑类。

用法示例：
    python prepare_topk.py --topk 8 --per-class 500
    python prepare_topk.py --topk 12 --per-class 300 --ratios 0.7 0.15 0.15
    python prepare_topk.py --topk 8 --per-class 500 --dry-run   # 只看会抽什么，不落盘
"""
import argparse
import os
import random
import shutil
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_SOURCE = (
    r"D:\智能体\data\data_collection_classify\mineral\processed\images\species"
)
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))       # .../mineral/scripts/utils
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_THIS_DIR))    # .../mineral
DEFAULT_OUT = os.path.join(_PROJECT_ROOT, "8classes", "data")  # 数据集落在 8classes/data
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


def scan_classes(source):
    """返回 {类名: [图片文件名...]}"""
    classes = {}
    if not os.path.isdir(source):
        sys.exit("源目录不存在: %s" % source)
    for name in sorted(os.listdir(source)):
        d = os.path.join(source, name)
        if not os.path.isdir(d):
            continue
        files = [
            f
            for f in os.listdir(d)
            if os.path.splitext(f)[1].lower() in IMAGE_EXTS
            and os.path.isfile(os.path.join(d, f))
        ]
        if files:
            classes[name] = files
    return classes


def plot_distribution(picked, per_class, out_dir):
    """保存 Top-K 各类图片数量分布柱状图到 out_dir/class_distribution.png。"""
    names = [n for n, _ in picked]
    avail = [len(files) for _, files in picked]
    taken = [min(per_class, n) for n in avail]
    fig, ax = plt.subplots(figsize=(max(8, len(names) * 1.3), 5))
    ax.bar(names, avail, color="#4C72B0", label="可用数量")
    ax.bar(names, taken, color="#C44E52", alpha=0.55, label="抽取数量")
    ax.set_xlabel("类别")
    ax.set_ylabel("图片数量")
    ax.set_title("Top-%d 类图片数量分布" % len(picked))
    ax.legend()
    for i, (a, t) in enumerate(zip(avail, taken)):
        ax.text(i, a, str(a), ha="center", va="bottom", fontsize=9, color="#4C72B0")
        ax.text(i, t, str(t), ha="center", va="bottom", fontsize=9, color="#C44E52")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    save = os.path.join(out_dir, "class_distribution.png")
    fig.savefig(save, dpi=150)
    plt.close(fig)
    print("类别分布图已保存: %s" % save)


def main():
    ap = argparse.ArgumentParser(description="从大库抽取 Top-K 类构建数据集")
    ap.add_argument("--source", default=DEFAULT_SOURCE, help="大库 species 目录")
    ap.add_argument("--out", default=DEFAULT_OUT, help="输出 data 目录")
    ap.add_argument("--topk", type=int, default=8, help="取样本量最多的前 K 类")
    ap.add_argument(
        "--per-class", type=int, default=500, help="每类抽取张数（不足则全取）"
    )
    ap.add_argument(
        "--ratios", type=float, nargs=3, default=[0.6, 0.2, 0.2], help="train/val/test 比例"
    )
    ap.add_argument("--seed", type=int, default=42, help="随机种子，保证可复现")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不复制文件")
    args = ap.parse_args()

    r_tr, r_va, r_te = args.ratios
    total_ratio = r_tr + r_va + r_te
    if abs(total_ratio - 1.0) > 1e-6:
        sys.exit("train/val/test 比例之和必须为 1，当前为 %.3f" % total_ratio)

    classes = scan_classes(args.source)
    if not classes:
        sys.exit("源目录下没有找到任何类别: %s" % args.source)

    ranked = sorted(classes.items(), key=lambda kv: len(kv[1]), reverse=True)
    if args.topk > len(ranked):
        print("警告: 源库只有 %d 个类，topk 自动降为 %d" % (len(ranked), len(ranked)))
    picked = ranked[: args.topk]

    print("=" * 60)
    print("源库: %s" % args.source)
    print("共发现 %d 个类，取 Top-%d：" % (len(ranked), len(picked)))
    for i, (name, files) in enumerate(picked, 1):
        print("  %2d. %-14s 可用 %5d 张，抽取 %4d 张" % (i, name, len(files), min(args.per_class, len(files))))
    print("=" * 60)

    rng = random.Random(args.seed)
    plan = []
    for name, files in picked:
        n = min(args.per_class, len(files))
        sampled = rng.sample(files, n) if n < len(files) else list(files)
        rng.shuffle(sampled)
        n_tr = int(n * r_tr)
        n_va = int(n * r_va)
        splits = {
            "train": sampled[:n_tr],
            "val": sampled[n_tr : n_tr + n_va],
            "test": sampled[n_tr + n_va :],
        }
        plan.append((name, splits))

    if args.dry_run:
        print("\n[dry-run] 目录结构预览（未复制任何文件）:")
        for name, splits in plan:
            print("  %-14s train=%4d val=%4d test=%4d" % (name, len(splits["train"]), len(splits["val"]), len(splits["test"])))
        return

    for name, splits in plan:
        for split, files in splits.items():
            dst_dir = os.path.join(args.out, split, name)
            os.makedirs(dst_dir, exist_ok=True)
            for f in files:
                src = os.path.join(args.source, name, f)
                dst = os.path.join(dst_dir, f)
                if not os.path.exists(dst):
                    shutil.copy2(src, dst)

    plot_distribution(picked, args.per_class, args.out)
    print("\n完成，数据集输出到: %s" % args.out)
    print("\n%-16s %8s %8s %8s %8s" % ("类别", "train", "val", "test", "合计"))
    print("-" * 52)
    tot = {"train": 0, "val": 0, "test": 0}
    for name, splits in plan:
        row = [len(splits[s]) for s in ("train", "val", "test")]
        for k, s in enumerate(("train", "val", "test")):
            tot[s] += row[k]
        print("%-16s %8d %8d %8d %8d" % (name, row[0], row[1], row[2], sum(row)))
    print("-" * 52)
    print(
        "%-16s %8d %8d %8d %8d"
        % ("合计", tot["train"], tot["val"], tot["test"], sum(tot.values()))
    )


if __name__ == "__main__":
    main()
