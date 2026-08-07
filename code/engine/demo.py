"""规则通道交互式 Demo — 输入物理性质或自然语言描述，查看矿物匹配排名

用法:
    python -m engine.demo                  # 交互模式，逐项输入物理性质
    python -m engine.demo --quick --hardness 7 --streak white --luster vitreous
    python -m engine.demo --nl             # 自然语言模式，用中文描述石头
    python -m engine.demo --nl --desc "暗绿色长柱状，刀能划动，条痕白色"
"""

import argparse
from engine.physical_filter import PhysicalFilter, Observation


def interactive():
    """逐项提示用户输入物理性质"""
    print("=" * 56)
    print("  规则通道 — 物理性质匹配 Demo")
    print("  直接回车跳过未知项")
    print("=" * 56)
    print()

    h = input("  硬度 (0-10, 如 7.0): ").strip()
    try:
        hardness = float(h) if h else None
    except ValueError:
        print("  输入无效，已忽略")
        hardness = None

    streak = input("  条痕颜色 (white/gray/black/greenish/...): ").strip() or None

    luster = input("  光泽 (vitreous/metallic/pearly/greasy/dull/...): ").strip() or None

    color_raw = input("  颜色 (逗号分隔, 如 dark green, black): ").strip()
    color = [c.strip() for c in color_raw.split(",") if c.strip()] if color_raw else None

    crystal_system = input("  晶系 (triclinic/monoclinic/orthorhombic/trigonal/hexagonal/isometric/...): ").strip() or None

    habit_raw = input("  晶习 (逗号分隔, 如 prismatic, granular): ").strip()
    crystal_habit = [h.strip() for h in habit_raw.split(",") if h.strip()] if habit_raw else None

    sg = input("  比重 (如 2.65): ").strip()
    try:
        specific_gravity = float(sg) if sg else None
    except ValueError:
        print("  输入无效，已忽略")
        specific_gravity = None

    print()
    print("-" * 56)
    print("  匹配中...")
    print("-" * 56)

    return Observation(
        hardness=hardness,
        streak=streak,
        luster=luster,
        color=color,
        crystal_system=crystal_system,
        crystal_habit=crystal_habit,
        specific_gravity=specific_gravity,
    )


def quick(args):
    """从命令行参数构造 Observation"""
    color = [c.strip() for c in args.color.split(",") if c.strip()] if args.color else None
    habit = [h.strip() for h in args.habit.split(",") if h.strip()] if args.habit else None

    return Observation(
        hardness=args.hardness,
        streak=args.streak,
        luster=args.luster,
        color=color,
        crystal_system=args.crystal_system,
        crystal_habit=habit,
        specific_gravity=args.specific_gravity,
    )


def print_results(results, obs=None):
    """打印排名表格"""
    if not results:
        print("  (无匹配结果)")
        return

    print()
    print(f"  {'#':<3} {'矿物':<12} {'英文名':<28} {'得分':<8} {'命中字段'}")
    print(f"  {'-'*3} {'-'*12} {'-'*28} {'-'*8} {'-'*20}")

    for i, r in enumerate(results, 1):
        zh = r.name_zh[:10]
        en = r.name_en[:26]
        fields = ", ".join(r.matched_fields) if r.matched_fields else "-"
        bar = "#" * max(1, int(r.score * 20))
        print(f"  {i:<3} {zh:<12} {en:<28} {r.score:.3f} {bar:<6} {fields}")

    print()
    print(f"  共 {len(results)} 条结果")

    if len(results) >= 2 and results[0].score - results[1].score > 0.2:
        print(f"  [提示] Top-1 ({results[0].name_zh}) 领先第2名 {results[0].score - results[1].score:.2f} 分，置信度较高")


def run_physical(args):
    """物理性质模式（原有逻辑）"""
    if args.quick:
        obs = quick(args)
    else:
        obs = interactive()

    f = PhysicalFilter()
    results = f.match(obs, top_k=args.top_k)
    print_results(results)
    return results


def run_nl(args):
    """自然语言模式 — LLM 提取 + 匹配 + 解读"""
    from engine.nl_identify import identify_nl

    if args.desc:
        description = args.desc
    else:
        print("=" * 56)
        print("  自然语言鉴定模式 (Qwen2.5:3b)")
        print("  用中文描述你看到的矿物特征")
        print("=" * 56)
        print()
        description = input("  描述: ").strip()
        if not description:
            print("  未输入描述，退出。")
            return

    print()
    try:
        results, extracted, interpretation = identify_nl(description, top_k=args.top_k)
    except Exception as e:
        print(f"  NL 识别失败: {e}")
        return

    print()
    print("=" * 56)
    print("  匹配结果")
    print("=" * 56)
    print_results(results)

    print()
    print("=" * 56)
    print("  LLM 解读")
    print("=" * 56)
    print()
    print(f"  {interpretation}")
    print()

    return results


def main():
    parser = argparse.ArgumentParser(description="规则通道 — 物理性质矿物匹配")
    parser.add_argument("--nl", action="store_true", help="自然语言模式（用中文描述石头，LLM 提取 + 解读）")
    parser.add_argument("--desc", help="自然语言描述（配合 --nl 使用，跳过交互输入）")
    parser.add_argument("--quick", action="store_true", help="快速模式（命令行参数，跳过交互）")
    parser.add_argument("--hardness", type=float, help="莫氏硬度")
    parser.add_argument("--streak", help="条痕颜色")
    parser.add_argument("--luster", help="光泽")
    parser.add_argument("--color", help="颜色（逗号分隔）")
    parser.add_argument("--crystal-system", dest="crystal_system", help="晶系")
    parser.add_argument("--habit", help="晶习（逗号分隔）")
    parser.add_argument("--specific-gravity", dest="specific_gravity", type=float, help="比重")
    parser.add_argument("--top-k", dest="top_k", type=int, default=10, help="返回 Top-K（默认 10）")
    args = parser.parse_args()

    if args.nl:
        run_nl(args)
    else:
        run_physical(args)


if __name__ == "__main__":
    main()
