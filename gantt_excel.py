"""岩石矿物识别智能体 — 甘特图生成器（含 Sprint 计划）"""
import datetime as dt
import re
from pathlib import Path
import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter

PHASE_RE = re.compile(r"^\d+[\.、]")

# ── 色板 ──
C_HEADER_BG   = "FF5B9BD5"
C_HEADER_FONT = "000000"
C_WEEK_HDR    = "FFE7F3F8"
C_PHASE_BG    = "FFE7E6E6"
C_TASK_CHEN   = "FFA5D6A7"
C_TASK_LUO    = "FFB4D3F0"
C_TASK_ALL    = "FFD5D8DC"
C_MILESTONE   = "FFE8A33C"
C_TODAY_BG    = "FFF4D0CB"
C_STRIPE      = "FFF5F7FA"

THIN_BORDER = Border(
    left=Side(style="hair", color="D0D0D0"),
    right=Side(style="hair", color="D0D0D0"),
    top=Side(style="hair", color="D0D0D0"),
    bottom=Side(style="hair", color="D0D0D0"),
)
PHASE_BORDER = Border(bottom=Side(style="medium", color="B0B8C0"))

ALIGN_CC = Alignment(horizontal="center", vertical="center", wrap_text=True)
ALIGN_LC = Alignment(horizontal="left",   vertical="center", wrap_text=True)

FONT_TITLE  = Font(name="Microsoft YaHei", bold=True, size=18, color="000000")
FONT_HEADER = Font(name="Microsoft YaHei", bold=True, size=10, color=C_HEADER_FONT)
FONT_PHASE  = Font(name="Microsoft YaHei", bold=True, size=13, color="000000")
FONT_TASK   = Font(name="Microsoft YaHei", size=10, color="000000")
FONT_DATE   = Font(name="Microsoft YaHei", size=9,  color="000000")
FONT_WEEK   = Font(name="Microsoft YaHei", size=8,  color="000000")
FONT_BAR    = Font(name="Microsoft YaHei", size=8,  color="000000", bold=True)
FONT_MILE   = Font(name="Microsoft YaHei", size=11, color="000000", bold=True)

FILL_HEADER = PatternFill("solid", fgColor=C_HEADER_BG)
FILL_PHASE  = PatternFill("solid", fgColor=C_PHASE_BG)
FILL_STRIPE = PatternFill("solid", fgColor=C_STRIPE)
FILL_TODAY  = PatternFill("solid", fgColor=C_TODAY_BG)
FILL_WEEK   = PatternFill("solid", fgColor=C_WEEK_HDR)

# ====== 工具函数 ======

def parse_date(v):
    if v is None: return None
    if isinstance(v, dt.datetime): return v.date()
    if isinstance(v, dt.date): return v
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try: return dt.datetime.strptime(str(v).strip(), fmt).date()
        except ValueError: continue
    return None

def parse_progress(v) -> float:
    if v is None: return 0.0
    s = str(v).strip().replace("％", "%")
    try:
        if s.endswith("%"): return max(0.0, min(1.0, float(s[:-1]) / 100))
        val = float(s)
        return val / 100 if val > 1 else max(0.0, min(1.0, val))
    except ValueError: return 0.0

def wrap_text(s, cols=14):
    if len(s) <= cols: return s
    lines, rem = [], s
    while len(rem) > cols:
        cut = cols
        for sep in ["、", "，", "）", ")", " ", "·", "-"]:
            p = rem[:cols].rfind(sep)
            if p > cols // 2: cut = p + 1; break
        lines.append(rem[:cut])
        rem = rem[cut:]
    if rem: lines.append(rem)
    return "\n".join(lines)

def person_color(person):
    p = person.strip() if person else ""
    if p == "陈玉华": return C_TASK_CHEN
    if p == "罗金辉": return C_TASK_LUO
    if p == "全员":   return C_TASK_ALL
    return C_TASK_ALL

# ====== 读取两个文件并合并 ======

def read_file(excel_path):
    """读取一个Excel，返回 phases 列表。自动识别有无ID列的布局。"""
    wb = openpyxl.load_workbook(excel_path)
    ws = wb.active
    rows = [list(r) for r in ws.iter_rows(values_only=True)]

    # 自动检测列布局：col0="ID" → 有ID列偏移，col0="任务名称" → 无ID列
    header = rows[0] if rows else []
    col0 = str(header[0]).strip() if len(header) > 0 and header[0] else ""
    has_id_col = (col0 == "ID")

    if has_id_col:
        # 任务填色.xlsx 布局: col1=name, col2=start, col3=end, col4=dur, col5=status, col6=prog, col7=person, col8=dep, col9=desc
        off = 0
    else:
        # 任务.xlsx 布局: col0=name, col1=start, col2=end, col3=dur, col4=status, col5=prog, col6=person, col7=dep, col8=desc
        off = -1

    phases = []
    pending = []
    current_phase_person = ""
    seen_names = set()

    for ridx, row in enumerate(rows):
        if ridx == 0: continue
        ni = 1 + off  # name index
        name = str(row[ni]).strip() if len(row) > ni and row[ni] else ""
        if not name:
            continue

        if name in seen_names:
            continue
        seen_names.add(name)

        si = 2 + off; ei = 3 + off; di = 4 + off; sti = 5 + off; pi = 6 + off
        pei = 7 + off; depi = 8 + off; desi = 9 + off

        person_raw = str(row[pei]).strip() if len(row) > pei and row[pei] else ""
        dep_raw    = str(row[depi]).strip() if len(row) > depi and row[depi] else ""
        desc_raw   = str(row[desi]).strip() if len(row) > desi and row[desi] else ""
        is_milestone = (person_raw == "·")

        s = parse_date(row[si]) if len(row) > si else None
        e = parse_date(row[ei]) if len(row) > ei else None

        if s is None and e is None and PHASE_RE.match(name):
            current_phase_person = person_raw if person_raw and person_raw != "·" else ""
            phases.append({"name": name, "person": current_phase_person, "tasks": []})
            continue

        if is_milestone:
            person = current_phase_person
            milestone = True
        else:
            person = person_raw if person_raw else current_phase_person
            milestone = False

        task = {
            "name":       name,
            "start":      s,
            "end":        e,
            "duration":   str(row[di]).strip() if len(row) > di and row[di] else "",
            "status":     str(row[sti]).strip() if len(row) > sti and row[sti] else "未开始",
            "progress":   parse_progress(row[pi]) if len(row) > pi else 0.0,
            "milestone":  milestone,
            "person":     person,
            "depends_on": dep_raw,
            "description": desc_raw,
        }

        if phases:
            phases[-1]["tasks"].append(task)
        else:
            pending.append(task)

    if pending:
        phases.insert(0, {"name": "前置工作", "person": "", "tasks": pending})

    return [p for p in phases if p["tasks"]]

def merge_phases(phases1, phases2):
    """合并两个阶段列表，按阶段名去重，任务按名称去重"""
    all_phases = {}  # phase_name -> phase_dict
    all_tasks_in_phase = {}  # phase_name -> {task_name -> task_dict}

    for phases in [phases1, phases2]:
        for p in phases:
            pname = p["name"]
            if pname not in all_phases:
                all_phases[pname] = {"name": pname, "person": p["person"] or "", "tasks": []}
                all_tasks_in_phase[pname] = {}

            for t in p["tasks"]:
                tname = t["name"]
                if tname not in all_tasks_in_phase[pname]:
                    all_tasks_in_phase[pname][tname] = t
                else:
                    # 合并：保留更完整的描述、依赖等
                    exist = all_tasks_in_phase[pname][tname]
                    if t.get("description") and not exist.get("description"):
                        exist["description"] = t["description"]
                    if t.get("depends_on") and not exist.get("depends_on"):
                        exist["depends_on"] = t["depends_on"]

    # 保持原始顺序
    result = []
    for pname in all_phases:
        p = all_phases[pname]
        tasks = list(all_tasks_in_phase[pname].values())
        p["tasks"] = tasks
        result.append(p)

    return result

# ====== 甘特图构建 ======

def build_weeks(tasks):
    ends = [t["end"] for t in tasks if t["end"]]
    if not ends: return []
    project_start = dt.date(2026, 6, 23)
    w0 = project_start - dt.timedelta(days=project_start.weekday())
    wn = max(ends) + dt.timedelta(days=(6 - max(ends).weekday()) + 14)
    weeks = []
    d = w0
    while d <= wn:
        weeks.append(d)
        d += dt.timedelta(days=7)
    return weeks

def week_span(ts, te, weeks):
    if ts is None or te is None: return None, None
    s, e = ts.toordinal(), te.toordinal()
    wi = wj = None
    for idx, w in enumerate(weeks):
        ws_ = w.toordinal()
        we_ = ws_ + 6
        if s <= we_ and e >= ws_:
            if wi is None: wi = idx
            wj = idx
    return wi, wj

def build_gantt(phases, out_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "甘特图"

    all_tasks = []
    for p in phases: all_tasks.extend(p["tasks"])

    weeks = build_weeks(all_tasks)
    if not weeks:
        print("[ERROR] 无有效日期"); return

    N_WEEKS = len(weeks)
    INFO_COLS = 8
    FWCOL = INFO_COLS + 1
    TODAY = dt.date.today()

    # ── 第 1 行：表头 + 月份 ──
    headers = ["任务名称", "开始时间", "结束时间", "工期", "执行情况", "完成比例", "前置任务", "任务描述"]
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=1, column=ci, value=h)
        c.font = FONT_HEADER; c.fill = FILL_HEADER; c.alignment = ALIGN_CC
        c.border = THIN_BORDER; c.number_format = '@'
    ws.row_dimensions[1].height = 24

    cur_key = None; mc = FWCOL
    for wi, w in enumerate(weeks):
        k = (w.year, w.month)
        if k != cur_key:
            if cur_key is not None:
                ws.merge_cells(start_row=1, start_column=mc,
                               end_row=1, end_column=FWCOL + wi - 1)
            cur_key = k; mc = FWCOL + wi
        c = ws.cell(row=1, column=FWCOL + wi, value=f"{w.month}月")
        c.font = FONT_HEADER; c.fill = FILL_HEADER; c.alignment = ALIGN_CC
        c.border = THIN_BORDER; c.number_format = '@'
    if cur_key is not None:
        ws.merge_cells(start_row=1, start_column=mc,
                       end_row=1, end_column=FWCOL + N_WEEKS - 1)

    # ── 第 2 行：周号 ──
    for wi, w in enumerate(weeks):
        we = w + dt.timedelta(days=6)
        c = ws.cell(row=2, column=FWCOL + wi,
                    value=f"{w.month}/{w.day}-{we.month}/{we.day}")
        c.font = FONT_WEEK; c.fill = FILL_WEEK; c.alignment = ALIGN_CC
        c.border = THIN_BORDER; c.number_format = '@'
    ws.row_dimensions[2].height = 20

    # ── 冻结 ──
    ws.freeze_panes = ws.cell(row=3, column=FWCOL)
    row = 3
    gti = 0

    for pi, phase in enumerate(phases):
        phase_person = phase.get("person", "")

        # 阶段标题
        ws.merge_cells(start_row=row, start_column=1, end_row=row,
                       end_column=FWCOL + N_WEEKS - 1)
        title = phase["name"]
        if phase_person:
            title += f"    👤 负责人：{phase_person}"

        c = ws.cell(row=row, column=1, value=title)
        c.font = FONT_PHASE; c.fill = FILL_PHASE
        c.alignment = Alignment(horizontal="left", vertical="center")
        c.border = PHASE_BORDER; c.number_format = '@'
        ws.row_dimensions[row].height = 32
        row += 1

        for ti, t in enumerate(phase["tasks"]):
            even = (gti % 2 == 1); gti += 1
            ws.row_dimensions[row].height = 28
            bar_c = person_color(t["person"])

            # A: 任务名
            c = ws.cell(row=row, column=1, value=t["name"])
            c.font = FONT_TASK
            c.alignment = ALIGN_LC; c.border = THIN_BORDER; c.number_format = '@'

            # B: 开始（存为纯 date 对象，粘贴时保持日期格式）
            if t["start"]:
                dv = t["start"]
                if isinstance(dv, dt.datetime):
                    dv = dv.date()
                c = ws.cell(row=row, column=2, value=dv)
                c.number_format = 'YYYY-MM-DD'
            else:
                c = ws.cell(row=row, column=2, value="-")
                c.number_format = '@'
            c.font = FONT_DATE; c.alignment = ALIGN_CC; c.border = THIN_BORDER

            # C: 结束（存为纯 date 对象，粘贴时保持日期格式）
            if t["end"]:
                dv = t["end"]
                if isinstance(dv, dt.datetime):
                    dv = dv.date()
                c = ws.cell(row=row, column=3, value=dv)
                c.number_format = 'YYYY-MM-DD'
            else:
                c = ws.cell(row=row, column=3, value="-")
                c.number_format = '@'
            c.font = FONT_DATE; c.alignment = ALIGN_CC; c.border = THIN_BORDER

            # D: 工期
            c = ws.cell(row=row, column=4, value=t["duration"])
            c.font = FONT_DATE; c.alignment = ALIGN_CC; c.border = THIN_BORDER; c.number_format = '@'

            # E: 执行情况
            status_color = ("2E7D32" if t["status"] == "已完成"
                       else "1565C0" if t["status"] == "进行中"
                       else "888888")
            c = ws.cell(row=row, column=5, value=t["status"])
            c.font = Font(name="Microsoft YaHei", size=9, color="000000", bold=True)
            c.alignment = ALIGN_CC; c.border = THIN_BORDER; c.number_format = '@'

            # F: 完成比例
            c = ws.cell(row=row, column=6, value=f"{int(t['progress'] * 100)}%")
            c.font = Font(name="Microsoft YaHei", size=9, color="000000")
            c.alignment = ALIGN_CC; c.border = THIN_BORDER; c.number_format = '@'

            # G: 前置任务
            c = ws.cell(row=row, column=7, value=t.get("depends_on", ""))
            c.font = Font(name="Microsoft YaHei", size=8, color="000000")
            c.alignment = ALIGN_CC; c.border = THIN_BORDER; c.number_format = '@'

            # H: 任务描述
            desc = t.get("description", "")
            c = ws.cell(row=row, column=8, value=desc if desc else "")
            c.font = Font(name="Microsoft YaHei", size=8, color="000000")
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            c.border = THIN_BORDER; c.number_format = '@'

            # 隔行底色
            if even:
                for ci in range(1, INFO_COLS + 1):
                    ws.cell(row=row, column=ci).fill = FILL_STRIPE

            # ── 甘特区 ──
            wi, wj = week_span(t["start"], t["end"], weeks)

            for ci in range(N_WEEKS):
                col = FWCOL + ci
                cell = ws.cell(row=row, column=col)
                cell.border = THIN_BORDER
                cell.alignment = ALIGN_CC; cell.number_format = '@'

                w_start = weeks[ci]
                w_end   = w_start + dt.timedelta(days=6)
                is_today = (w_start <= TODAY <= w_end)

                if wi is not None and wi <= ci <= wj:
                    cell.fill = PatternFill("solid", fgColor=bar_c)

                    mid = (wi + wj) // 2
                    if ci == wi:
                        cell.value = "▶"; cell.font = FONT_BAR
                    elif ci == wj:
                        cell.value = "◀"; cell.font = FONT_BAR
                    elif ci == mid and wj - wi >= 3:
                        if t["progress"] >= 1:
                            cell.value = "✓"
                            cell.font = Font(name="Microsoft YaHei", size=9, color="000000", bold=True)
                        elif t["status"] == "进行中":
                            cell.value = "●"
                            cell.font = Font(name="Microsoft YaHei", size=7, color="000000")
                        else:
                            cell.font = FONT_BAR
                    else:
                        cell.font = FONT_BAR

                elif is_today:
                    cell.fill = PatternFill("solid", fgColor="FFFFF8F6")

            row += 1

        if pi < len(phases) - 1:
            ws.row_dimensions[row].height = 10
            row += 1

    # ── 列宽 ──
    ws.column_dimensions["A"].width = 48     # 任务名称
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 8
    ws.column_dimensions["E"].width = 10
    ws.column_dimensions["F"].width = 10
    ws.column_dimensions["G"].width = 16
    ws.column_dimensions["H"].width = 40
    for ci in range(N_WEEKS):
        ws.column_dimensions[get_column_letter(FWCOL + ci)].width = 5.5

    # ── 图例 ──
    row += 1
    ws.row_dimensions[row].height = 22
    legends = [
        (C_TASK_CHEN, "陈玉华"),
        (C_TASK_LUO,  "罗金辉"),
        (C_TASK_ALL,  "全员"),
        (C_TODAY_BG,  "今天"),
    ]
    for li, (clr, label) in enumerate(legends):
        col = FWCOL + li * 3
        c = ws.cell(row=row, column=col, value="  ")
        c.fill = PatternFill("solid", fgColor=clr)
        c.border = THIN_BORDER
        c = ws.cell(row=row, column=col + 1, value=label)
        c.font = Font(name="Microsoft YaHei", size=9, color="000000")
        c.alignment = ALIGN_LC; c.number_format = '@'

    try:
        wb.save(out_path)
        print(f"[OK] 已保存: {out_path}")
    except PermissionError:
        alt = str(Path(out_path).with_stem(Path(out_path).stem + "_v2"))
        wb.save(alt)
        print(f"[OK] 已保存: {alt}")
        print(f"[WARN] 原文件被锁定（请关闭 Excel 后重新运行）")

# ====== 入口 ======

# ── 详细任务数据 ──
# 格式: (name, start, end, duration, status, progress, depends_on, description)
# name 以 "★ " 开头表示里程碑; 立项合同自动归入前置工作
_TASKS = [
    # ── 第一阶段：数据收集与基础建设（2026-06-23 ~ 12-14） ──
    ("立项合同", "2026-06-23", "2026-07-03", "11天", "未开始", 0.0, "—",
     "合同签署，项目正式启动。"),

    ("公开数据收集整理", "2026-07-06", "2026-07-20", "15天", "未开始", 0.0, "立项合同",
     "收集典型矿物岩石手标本图像、薄片图像与光谱数据，按类别分类整理，建立原始数据库目录结构。"),

    ("矿物信息库搭建（首批数据录入）", "2026-07-21", "2026-08-03", "14天", "未开始", 0.0, "公开数据收集整理",
     "录入首批常见矿物的物理化学性质数据，完成信息库结构设计与编目体系定版。"),

    ("矿物信息库扩充与岩石分类规则整理", "2026-08-04", "2026-08-24", "21天", "未开始", 0.0, "矿物信息库搭建（首批数据录入）",
     "扩充矿物属性库，编写代表性岩石类型的矿物组合规则。含暑假，工作量已调整。"),

    ("矿物信息库收尾与矿物共生关系整理", "2026-08-25", "2026-09-21", "28天", "未开始", 0.0, "矿物信息库扩充与岩石分类规则整理",
     "收尾矿物属性库，完成岩石规则与共生关系整理，建立数据校验机制。"),

    ("物理性质鉴定与光谱预处理功能开发", "2026-09-22", "2026-10-19", "28天", "未开始", 0.0, "矿物信息库收尾与矿物共生关系整理",
     "实现物理性质组合检索与智能引导，开发光谱预处理与质量检测功能。"),

    ("光谱比对功能与参考数据库建设", "2026-10-20", "2026-11-02", "14天", "未开始", 0.0, "物理性质鉴定与光谱预处理功能开发",
     "开发光谱比对算法，建设标准参考库，补充完善光谱与图像参考数据。"),

    ("图像鉴定功能开发（特征提取与智能检索）", "2026-11-03", "2026-11-16", "14天", "未开始", 0.0, "光谱比对功能与参考数据库建设",
     "部署图像视觉识别能力，提取颜色纹理等视觉特征，跑通首批矿物图像特征提取。"),

    ("图像鉴定功能完善与多通道初次联合调试", "2026-11-17", "2026-12-14", "28天", "未开始", 0.0, "图像鉴定功能开发（特征提取与智能检索）",
     "开发图像质量检测与多目标分割，整理基准图像库，完成各通道首次联合调试。"),

    # ── 第二阶段：智能体核心开发（2026-12-15 ~ 2027-02-08） ──
    ("多通道协同鉴定与岩石类型推断", "2026-12-15", "2026-12-28", "14天", "未开始", 0.0, "图像鉴定功能完善与多通道初次联合调试",
     "实现多通道级联鉴定，建立互斥约束与置信度机制，开发岩石类型推理功能。"),

    ("系统上线部署（接口、交互、报告生成）", "2026-12-29", "2027-01-11", "14天", "未开始", 0.0, "多通道协同鉴定与岩石类型推断",
     "搭建系统接口与交互工具，实现鉴定报告自动生成与引导对话，完成首次性能测试。"),

    ("岩石薄片鉴定功能开发（数据准备与模型训练）", "2027-01-12", "2027-01-25", "14天", "未开始", 0.0, "系统上线部署（接口、交互、报告生成）",
     "整理薄片显微图像数据集，完成预处理，训练岩石薄片自动分类模型。"),

    ("岩石薄片鉴定功能接入主系统", "2027-01-26", "2027-02-08", "14天", "未开始", 0.0, "岩石薄片鉴定功能开发（数据准备与模型训练）",
     "开发薄片鉴定功能模块，支持双偏光输入，接入主系统并完成端到端测试。"),

    # ── 第三阶段：系统集成与优化（2027-02-09 ~ 04-19） ──
    ("图像鉴定精度优化", "2027-02-09", "2027-02-22", "14天", "未开始", 0.0, "岩石薄片鉴定功能接入主系统",
     "利用已采集图像精调识别模型，探索备选优化方案，确定最终分析权重。"),

    ("系统性能检测与问题诊断", "2027-02-23", "2027-03-08", "14天", "未开始", 0.0, "图像鉴定精度优化",
     "全链路性能测试与优化，分析鉴定错误模式，定位薄弱环节并制定改进方案。"),

    ("系统薄弱环节针对性改进", "2027-03-09", "2027-03-22", "14天", "未开始", 0.0, "系统性能检测与问题诊断",
     "针对性改进薄弱环节，优化筛选策略，与地质推断团队对齐接口格式。"),

    ("地质推断模块对接准备", "2027-03-23", "2027-04-05", "14天", "未开始", 0.0, "系统薄弱环节针对性改进",
     "编写地质推断适配层，用模拟数据完成接口联调，对齐数据接口格式。"),

    ("链路自测与集成准备", "2027-04-06", "2027-04-19", "14天", "未开始", 0.0, "地质推断模块对接准备",
     "完成物理性质→光谱→图像全链路回归测试，确认地质推断模块就绪。"),

    # ── 第四阶段：打磨收尾（2027-04-20 ~ 06-07） ──
    ("全部鉴定通道联合集成", "2027-04-20", "2027-05-10", "21天", "未开始", 0.0, "链路自测与集成准备",
     "地质推断正式接入，完成全通道联调，双路径汇合校验与端到端测试。"),

    ("系统性能终验与合同指标自测", "2027-05-11", "2027-05-17", "7天", "未开始", 0.0, "全部鉴定通道联合集成",
     "全通道性能终验与优化，逐项自测合同技术指标，不达标项紧急补救。"),

    ("交付数据整理打包", "2027-05-18", "2027-05-24", "7天", "未开始", 0.0, "系统性能终验与合同指标自测",
     "打包全部交付物（图像库、薄片库、光谱库、图数据集），进行完整性校验。"),

    ("交付文档编写", "2027-05-18", "2027-05-24", "7天", "未开始", 0.0, "系统性能终验与合同指标自测",
     "编写交付文档（预处理手册、标注规范、模型说明、接口文档、部署说明）。"),

    ("交付物与文档终审定稿", "2027-05-25", "2027-05-31", "7天", "未开始", 0.0, "交付数据整理打包、交付文档编写",
     "交付物与文档终验定稿，交叉审核确保与系统实际一致。"),

    ("预验收测试与系统冻结", "2027-06-01", "2027-06-07", "7天", "未开始", 0.0, "交付物与文档终审定稿",
     "模拟甲方验收，准备验收材料，修复问题后系统冻结。"),

    # ── 第五阶段：交付验收（2027-06-08 ~ 07-05） ──
    ("甲方数据对接与环境部署", "2027-06-08", "2027-06-21", "14天", "未开始", 0.0, "预验收测试与系统冻结",
     "接入甲方地质图与化探数据，完成坐标校验，在甲方环境部署系统并联调。"),

    ("试点运行与正式验收", "2027-06-22", "2027-07-05", "14天", "未开始", 0.0, "甲方数据对接与环境部署",
     "试点运行并收集反馈，正式验收（功能、性能、数据一致性），签署验收报告。"),
]

def build_phases_from_detailed():
    """从详细任务列表构建 前置工作 和 罗金辉 阶段"""
    pre_tasks = []
    luo_tasks = []

    for name, s_str, e_str, dur, status, prog, dep, desc in _TASKS:
        task = {
            "name":       name,
            "start":      parse_date(s_str),
            "end":        parse_date(e_str),
            "duration":   dur,
            "status":     status,
            "progress":   prog,
            "milestone":  False,
            "person":     "罗金辉",
            "depends_on": dep,
            "description": desc,
        }

        if name == "立项合同":
            task["person"] = ""
            pre_tasks.append(task)
        else:
            luo_tasks.append(task)

    pre_phase = {"name": "前置工作", "person": "", "tasks": pre_tasks}
    luo_phase = {"name": "2.智能体开发技术", "person": "罗金辉", "tasks": luo_tasks}
    return pre_phase, luo_phase

def main():
    here = Path(__file__).resolve().parent
    f1 = here / "任务填色.xlsx"
    f2 = here / "任务.xlsx"
    out = here / "甘特图.xlsx"

    # 读取两个源文件，仅保留陈玉华阶段
    print("[INFO] 读取 任务填色.xlsx ...")
    p1 = read_file(str(f1))
    print(f"  => {len(p1)} 阶段, {sum(len(x['tasks']) for x in p1)} 任务")

    print("[INFO] 读取 任务.xlsx ...")
    p2 = read_file(str(f2))
    print(f"  => {len(p2)} 阶段, {sum(len(x['tasks']) for x in p2)} 任务")

    print("[INFO] 合并去重 ...")
    merged = merge_phases(p1, p2)

    # 仅保留陈玉华阶段，过滤掉旧的前置工作和罗金辉阶段
    chen_phases = [p for p in merged if "陈玉华" in (p.get("person") or "")]

    # 从详细任务数据构建前置工作和罗金辉阶段
    pre_phase, luo_phase = build_phases_from_detailed()

    # 组装最终阶段列表
    all_phases = [pre_phase] + chen_phases + [luo_phase]

    total = sum(len(p["tasks"]) for p in all_phases)
    print(f"  => {len(all_phases)} 阶段, {total} 任务")

    for p in all_phases:
        pname = p['name'].encode('gbk', errors='replace').decode('gbk')
        print(f"  {pname} ({p.get('person','')}) - {len(p['tasks'])} 任务")
        for t in p["tasks"]:
            tname = t['name'][:50].encode('gbk', errors='replace').decode('gbk')
            status = t.get('status', '?')
            print(f"    - {tname}  [{t.get('person','')}]  {status}")

    build_gantt(all_phases, str(out))

if __name__ == "__main__":
    main()
