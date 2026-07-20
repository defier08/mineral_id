"""
岩石矿物识别智能体 — 任务甘特图生成器（干净版）
=============================================
按阶段拆分，条内无文字，日期/工期统一右侧列对齐，永不重叠。

用法:
    python gantt_chart.py
"""

import argparse
import datetime as dt
import re
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.font_manager as fm
import matplotlib.patches as mpatches
import matplotlib.ticker as mticker
import openpyxl


# ======   视觉常量   ========================================================

# 每条任务一个颜色，循环使用
BAR_COLORS = [
    "#64A0BF", "#529B86", "#BE964D", "#A5648D",
    "#7483BF", "#CD7E4C", "#90979E",
]

PHASE_BAND_COLOR   = "#EAF0F5"      # 阶段标题行底色
PHASE_TITLE_COLOR  = "#2C4458"      # 阶段标题字色
GRID_COLOR         = "#E5E5E5"
TODAY_LINE_COLOR   = "#D0433A"
MILESTONE_COLOR    = "#DA972B"

FONT_CANDIDATES = ["Microsoft YaHei", "Noto Sans SC", "SimHei", "KaiTi"]

FIGURE_WIDTH   = 20          # 图宽（英寸）
ROW_HEIGHT     = 1.05        # 行距
BAR_HEIGHT     = 0.52        # 条高
FONT_LABEL     = 10.5        # 左侧任务名
FONT_PHASE     = 13          # 阶段标题
FONT_ANNO      = 9           # 右侧日期列
FONT_TITLE     = 16
OUTPUT_DPI     = 150

PHASE_RE = re.compile(r"^\d+[\.、]")


# ======   工具   ============================================================

def setup_font() -> str:
    available = {f.name for f in fm.fontManager.ttflist}
    for font in FONT_CANDIDATES:
        if font in available:
            plt.rcParams["font.sans-serif"] = [font, "DejaVu Sans"]
            plt.rcParams["axes.unicode_minus"] = False
            return font
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return "DejaVu Sans"


def wrap(s: str, cols: int = 14) -> str:
    """过长文本自动折行。"""
    if len(s) <= cols:
        return s
    lines = []
    rem = s
    while len(rem) > cols:
        cut = cols
        for sep in ["、", "，", "）", ")", " ", "·", "-"]:
            p = rem[:cols].rfind(sep)
            if p > cols // 2:
                cut = p + (0 if sep in (" ", "）", ")", "-") else 1)
                break
        lines.append(rem[:cut])
        rem = rem[cut:]
    if rem:
        lines.append(rem)
    return "\n".join(lines)


# ======   数据读取   ========================================================

def parse_date(v):
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    for f in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return dt.datetime.strptime(str(v).strip(), f).date()
        except ValueError:
            continue
    return None


def parse_progress(v) -> float:
    if v is None:
        return 0.0
    s = str(v).strip().replace("％", "").replace("%", "")
    if s == "":
        return 0.0
    try:
        return max(0.0, min(1.0, float(s) / 100.0))
    except ValueError:
        return 0.0


def read_phases(excel_path: str):
    """按阶段标题分组，标题前的任务暂存、归入第一个阶段。"""
    wb = openpyxl.load_workbook(excel_path)
    ws = wb[wb.sheetnames[0]]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]

    phases = []
    pending = []

    for ridx, row in enumerate(rows):
        if ridx == 0:                           # 表头
            continue
        name = str(row[0]).strip() if row[0] else ""
        if not name:
            continue

        s = parse_date(row[1]) if len(row) > 1 else None
        e = parse_date(row[2]) if len(row) > 2 else None

        # 阶段标题
        if s is None and e is None and PHASE_RE.match(name):
            phases.append({"name": name, "tasks": []})
            if len(phases) == 1 and pending:
                phases[0]["tasks"].extend(pending)
                pending = []
            continue

        # 普通任务
        task = {
            "name": name, "start": s, "end": e,
            "duration": str(row[3]).strip() if len(row)>3 and row[3] else "",
            "status":   str(row[4]).strip() if len(row)>4 and row[4] else "未开始",
            "progress": parse_progress(row[5]) if len(row)>5 else 0.0,
            "milestone": (len(row)>6 and row[6] is not None
                          and str(row[6]).strip()=="·"),
            "depends_on": str(row[7]).strip() if len(row)>7 and row[7] else "",
            "notes":      str(row[8]).strip() if len(row)>8 and row[8] else "",
        }

        if phases:
            phases[-1]["tasks"].append(task)
        else:
            pending.append(task)

    if not phases and pending:
        phases.append({"name": "全部任务", "tasks": pending})
    return phases


# ======   绘制一个阶段   ====================================================

def draw_phase(phase, out_path, project="岩石矿物识别智能体"):
    name = phase["name"]
    tasks = phase["tasks"]
    if not tasks:
        return

    # ── 构建 entries：阶段标题 + 任务 ──
    entries = [{"type": "phase", "name": name}] \
              + [{"type": "task", **t} for t in tasks]
    n = len(entries)

    # ── 画布 ──
    fig_h = max(6, n * ROW_HEIGHT + 4.2)
    fig, ax = plt.subplots(figsize=(FIGURE_WIDTH, fig_h))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    # ── 时间范围 ──
    starts = [t["start"] for t in tasks if t["start"]]
    ends   = [t["end"]   for t in tasks if t["end"]]
    g_start_days = min(starts).toordinal()
    g_end_days   = max(ends).toordinal()

    x_min = g_start_days - 14
    x_max = g_end_days   + 52            # 右侧留 52 天给信息列
    desc_x = g_end_days + 8              # 右侧信息列起始 X

    name_to_idx = {t["name"]: (i+1) for i, t in enumerate(tasks)}
    y_labels = []

    # ── 隔行底色 ──
    for i, e in enumerate(entries):
        if e["type"] == "task" and i % 2 == 1:
            ax.axhspan(i-0.5, i+0.5, color="#F7F9FB", zorder=0)

    # ── 逐行绘制 ──
    for i, e in enumerate(entries):
        y = i

        # --- 阶段标题行 ---
        if e["type"] == "phase":
            ax.axhspan(i-0.5, i+0.5, color=PHASE_BAND_COLOR, zorder=0)
            y_labels.append(e["name"])
            continue

        # --- 任务 ---
        y_labels.append(wrap(e["name"], 14))

        if e["start"] is None or e["end"] is None:
            # 无日期：画虚线提示
            ax.axhline(y=y, color=GRID_COLOR, ls="--", lw=1)
            ax.text(desc_x, y, "[ 日期待定 ]", va="center", ha="left",
                    fontsize=7.5, color="#CCC")
            continue

        s = e["start"].toordinal()
        ed = e["end"].toordinal()
        dur = max(ed - s, 1)
        c = BAR_COLORS[i % len(BAR_COLORS)]
        p = e["progress"]

        # --- 计划条（浅底）---
        ax.barh(y, dur, BAR_HEIGHT, left=s, color=c,
                edgecolor="white", lw=0.8, alpha=0.28, zorder=3)

        # --- 未开始 → 斜纹 ---
        if e["status"] == "未开始":
            ax.barh(y, dur, BAR_HEIGHT, left=s, fill=False,
                    edgecolor=c, lw=1.0, hatch="//",
                    alpha=0.55, zorder=4)

        # --- 已完进度（实色覆盖）---
        if p > 0:
            ax.barh(y, max(dur * p, 0.5), BAR_HEIGHT, left=s,
                    color=c, edgecolor="white", lw=0.3,
                    alpha=0.95, zorder=5)

        # --- 里程碑 ---
        if e["milestone"]:
            ax.scatter(s + dur/2, y, s=140, marker="D",
                       color=MILESTONE_COLOR, ec="white", lw=1.2, zorder=7)
            ax.text(s + dur/2, y, "★", va="center", ha="center",
                    fontsize=11, color=MILESTONE_COLOR, zorder=8)

        # --- 右侧信息列：日期 + 工期 ---
        lbl = f"{e['start']:%m/%d} – {e['end']:%m/%d}"
        if e["duration"]:
            lbl += f"    {e['duration']}"
        ax.text(desc_x, y, lbl, va="center", ha="left",
                fontsize=FONT_ANNO, color="#888")

    # ── 依赖箭头 ──
    for i, e in enumerate(entries):
        if e["type"] != "task" or not e["depends_on"] or not e["start"]:
            continue
        pre = name_to_idx.get(e["depends_on"])
        if pre is not None and entries[pre]["end"] is not None:
            ax.annotate("", xy=(e["start"].toordinal()-0.5, i),
                        xytext=(entries[pre]["end"].toordinal()+0.5, pre),
                        arrowprops=dict(arrowstyle="->", color="#C0C0C0",
                                        lw=1.0,
                                        connectionstyle="arc3,rad=0.12"),
                        zorder=2)

    # ── 坐标轴 ──
    ax.set_xlim(x_min, x_max)
    ax.set_yticks(range(n))
    ax.set_yticklabels(y_labels, fontsize=FONT_LABEL)
    ax.tick_params(axis="y", length=0, pad=16)

    for idx, e in enumerate(entries):
        if e["type"] == "phase":
            lab = ax.get_yticklabels()[idx]
            lab.set_fontweight("bold")
            lab.set_fontsize(FONT_PHASE)
            lab.set_color(PHASE_TITLE_COLOR)

    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(
        lambda x, _: f"{dt.date.fromordinal(int(x)).year}年{dt.date.fromordinal(int(x)).month}月"
        if dt.date.fromordinal(int(x)).month==1
        else f"{dt.date.fromordinal(int(x)).month}月"))
    ax.tick_params(axis="x", labelsize=9.5)

    # ── 今天线 ──
    today = dt.date.today()
    if g_start_days <= today.toordinal() <= g_end_days:
        ax.axvline(x=today.toordinal(), color=TODAY_LINE_COLOR,
                   ls="--", lw=1.4, alpha=0.55, zorder=8)
        ax.text(today.toordinal()+1.5, -0.5, "今天",
                fontsize=9, color=TODAY_LINE_COLOR, fontweight="bold",
                ha="left", va="bottom", clip_on=False,
                bbox=dict(facecolor="white", ec="none", alpha=0.92, pad=1.4))

    # ── 网格 / 装饰 ──
    ax.grid(axis="x", color=GRID_COLOR, lw=0.5, alpha=0.9)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#DDD")
    ax.invert_yaxis()

    # ── 标题 ──
    ax.set_title(f"{project} · {name}",
                 fontsize=FONT_TITLE, fontweight="bold",
                 pad=28, loc="left", color="#2B2B2B")

    # ── 图例 ──
    h = [
        mpatches.Patch(facecolor=BAR_COLORS[0], alpha=0.28, label="计划区间"),
        mpatches.Patch(facecolor=BAR_COLORS[0], alpha=0.95, label="实际进度"),
        mpatches.Patch(facecolor="none", ec=BAR_COLORS[0], hatch="//", label="未开始"),
        mpatches.Patch(facecolor=MILESTONE_COLOR, label="里程碑"),
        mpatches.Patch(facecolor=TODAY_LINE_COLOR, label="今天"),
    ]
    ax.legend(handles=h, loc="upper center",
              bbox_to_anchor=(0.5, -0.06), fontsize=9.5,
              framealpha=0.95, edgecolor="#E0E0E0", ncol=5,
              handlelength=1.4, columnspacing=2.0)

    fig.tight_layout(pad=2.0)
    fig.savefig(out_path, dpi=OUTPUT_DPI, bbox_inches="tight",
                facecolor="white", edgecolor="none")
    plt.close(fig)
    print(f"[OK] 已保存: {out_path}")


# ======   CLI   =============================================================

def main():
    p = argparse.ArgumentParser(description="岩石矿物识别智能体 · 甘特图")
    p.add_argument("-i", "--input", default=None, help="Excel 路径（默认: 任务.xlsx）")
    p.add_argument("-o", "--output", default=None, help="输出前缀（默认: 甘特图_阶段）")
    a = p.parse_args()

    here = Path(__file__).resolve().parent
    src  = a.input  or str(here / "任务.xlsx")
    out  = a.output or "甘特图_阶段"

    if not Path(src).exists():
        print(f"[ERROR] 文件不存在: {src}"); return

    setup_font()
    phases = read_phases(src)

    if not phases:
        print("[ERROR] 未读到阶段/任务"); return

    for idx, g in enumerate(phases, 1):
        print(f"[INFO] 阶段{idx}: {g['name']}  ({len(g['tasks'])} 任务)")
        for t in g["tasks"]:
            print(f"        {t['name']}")
        draw_phase(g, str(here / f"{out}{idx}.png"))

    total = sum(len(g["tasks"]) for g in phases)
    print(f"\n[INFO] {len(phases)} 阶段, {total} 任务完成")


if __name__ == "__main__":
    main()
