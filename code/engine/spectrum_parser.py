"""光谱文本解析：把文本表格转成波长与反射率序列，并给出质量检查结果。

只做纯计算，不读写文件、不访问网络；文件内容由调用方读入后传入。
支持逗号、制表符、分号、空格分隔，自动跳过注释行与表头；
一列视为只有反射率，两列及以上取前两列作为波长与反射率。
"""

import hashlib
import math
import re

# 分隔符：逗号、制表符、分号，或一段连续空白
_SPLIT = re.compile(r"[,\t;]+|\s+")

# 注释行前缀；分号已在分隔符里，这里只认井号和双斜杠
_COMMENTS = ("#", "//")

# 反射率高于该下限且不超过上限时，判定为百分比，除以 100 转成小数
_PERCENT_LOW = 2.0
_PERCENT_HIGH = 100.0

# 波长全部落在该区间时，判定单位为微米，乘以 1000 换成纳米
_MICRON_LOW = 0.2
_MICRON_HIGH = 20.0

# 换算后仍超出该范围，提示可能不是波长或单位异常
_NM_LOW = 100.0
_NM_HIGH = 100000.0

# 反射率合法区间，与 CompareSpectrumArgs 的校验保持一致
_REFLECT_LOW = -0.05
_REFLECT_HIGH = 2.0

# 摘要里首尾各展示几个点，完整序列不进工具返回值
_PREVIEW = 3


# 把单个字段转成有限浮点数；空字段、文字、NaN、inf 都返回 None。
def _to_float(token: str) -> float | None:
    try:
        value = float(token)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


# 从文本中抽取数值行，跳过空行、注释行和无法解析的表头。
#
# 参数:
#     text: 光谱文件的完整文本内容。
# 返回:
#     (数值行列表, 跳过的非数据行数)；每个数值行是各列浮点数组成的列表。
def _read_rows(text: str) -> tuple[list[list[float]], int]:
    rows: list[list[float]] = []
    skipped = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(_COMMENTS):
            continue
        tokens = [token for token in _SPLIT.split(line) if token]
        numbers = [_to_float(token) for token in tokens]
        if any(value is None for value in numbers):
            # 含文字的整行按表头或说明处理，不计入跳过统计
            if not rows:
                continue
            skipped += 1
            continue
        rows.append([value for value in numbers if value is not None])
    return rows, skipped


# 生成内容指纹，用于标识同一条曲线；不依赖随机数，重复解析可得到相同值。
def _fingerprint(series: list[float]) -> str:
    payload = ",".join(f"{value:.6f}" for value in series[:4096]).encode("utf-8")
    return hashlib.sha1(payload).hexdigest()[:12]


# 解析光谱文本，返回摘要、告警与序列指纹。
#
# 参数:
#     text: 光谱文件的完整文本内容，编码需由调用方先行解码。
#     max_points: 允许的最大采样点数，超过则报错而不是截断，避免静默丢数据。
# 返回:
#     成功时 ok 为 True，包含 points、wavelength、reflectance、warnings、
#     head/tail 预览与 series_id；失败时 ok 为 False 并给出 error。
#     wavelength 在只有一列时为 None，表示文件未提供波长。
def parse_spectrum(text: str, max_points: int = 20000) -> dict:
    if not text or not text.strip():
        return {"ok": False, "error": "文件内容为空"}

    rows, skipped = _read_rows(text)
    if not rows:
        return {"ok": False, "error": "没有解析到任何数值行，请确认文件是文本表格而非二进制格式"}

    if len(rows) > max_points:
        return {
            "ok": False,
            "error": f"采样点 {len(rows)} 超过上限 {max_points}，请先重采样或截取波段",
        }

    columns = min(len(row) for row in rows)
    warnings: list[str] = []
    if skipped:
        warnings.append(f"跳过 {skipped} 行无法解析的文本")

    # 一列只能拿到反射率；两列及以上取前两列，多余列忽略并提示
    if columns == 1:
        wavelengths: list[float] | None = None
        reflectances = [row[0] for row in rows]
    else:
        wavelengths = [row[0] for row in rows]
        reflectances = [row[1] for row in rows]
        if columns > 2:
            warnings.append(f"检测到 {columns} 列，只取前两列作为波长与反射率")

    # 波长单位换算：整段都落在微米区间时按微米处理
    unit = "nm"
    if wavelengths is not None:
        low, high = min(wavelengths), max(wavelengths)
        if _MICRON_LOW <= low and high <= _MICRON_HIGH:
            wavelengths = [value * 1000.0 for value in wavelengths]
            unit = "μm→nm"
            warnings.append("波长量级接近微米，已乘以 1000 换算为纳米")

    # 反射率形态：百分比还是小数
    peak = max(reflectances)
    if _PERCENT_LOW < peak <= _PERCENT_HIGH:
        reflectances = [value / 100.0 for value in reflectances]
        warnings.append("反射率最大值大于 2，按百分比处理并除以 100")

    # 异常值处理：超出合理区间的点直接剔除，并记录数量
    if wavelengths is None:
        kept = [
            value for value in reflectances
            if _REFLECT_LOW <= value <= _REFLECT_HIGH
        ]
        dropped = len(reflectances) - len(kept)
        reflectances = kept
    else:
        pairs = [
            (wave, value)
            for wave, value in zip(wavelengths, reflectances)
            if _REFLECT_LOW <= value <= _REFLECT_HIGH
        ]
        dropped = len(wavelengths) - len(pairs)
        wavelengths = [wave for wave, _ in pairs]
        reflectances = [value for _, value in pairs]

    if dropped:
        warnings.append(f"剔除 {dropped} 个反射率超出 [{_REFLECT_LOW}, {_REFLECT_HIGH}] 的点")
    if len(reflectances) < 8:
        return {"ok": False, "error": f"有效采样点仅 {len(reflectances)} 个，至少需要 8 个", "warnings": warnings}

    # 波长排序：多数仪器按升序输出，乱序时按波长重排以免后续比较错位
    input_monotonic = True
    if wavelengths is not None:
        disorder = sum(1 for a, b in zip(wavelengths, wavelengths[1:]) if b <= a)
        if disorder:
            input_monotonic = False
            pairs = sorted(zip(wavelengths, reflectances), key=lambda item: item[0])
            wavelengths = [wave for wave, _ in pairs]
            reflectances = [value for _, value in pairs]
            warnings.append(f"波长不单调，已按波长升序重排（{disorder} 处逆序）")
        if wavelengths[-1] < _NM_LOW or wavelengths[-1] > _NM_HIGH:
            warnings.append("波长范围超出 100–100000 nm，请确认单位是否匹配")

        # 等间隔是多数光谱仪的输出特征；间隔跳动说明采样不均，比较前可能需重采样
        steps = [b - a for a, b in zip(wavelengths, wavelengths[1:])]
        if steps and max(steps) > min(steps) * 1.5:
            warnings.append("波长间隔不均匀，与其他光谱比较前建议先重采样到统一网格")

    mean = sum(reflectances) / len(reflectances)
    wave_block = None
    if wavelengths is not None:
        span = wavelengths[-1] - wavelengths[0]
        wave_block = {
            "min": round(wavelengths[0], 3),
            "max": round(wavelengths[-1], 3),
            "step": round(span / (len(wavelengths) - 1), 4) if len(wavelengths) > 1 else 0.0,
            "unit": "nm",
            "input_monotonic": input_monotonic,
        }

    head = [
        [round(wave, 3), round(value, 4)] if wavelengths is not None else round(value, 4)
        for wave, value in zip(
            (wavelengths or [float(i) for i in range(len(reflectances))])[:_PREVIEW],
            reflectances[:_PREVIEW],
        )
    ]
    tail = [
        [round(wave, 3), round(value, 4)] if wavelengths is not None else round(value, 4)
        for wave, value in zip(
            (wavelengths or [float(i) for i in range(len(reflectances))])[-_PREVIEW:],
            reflectances[-_PREVIEW:],
        )
    ]

    return {
        "ok": True,
        "series_id": _fingerprint(reflectances),
        "points": len(reflectances),
        "has_wavelength": wavelengths is not None,
        "wavelength": wave_block,
        "reflectance": {
            "min": round(min(reflectances), 4),
            "max": round(max(reflectances), 4),
            "mean": round(mean, 4),
        },
        "head": head,
        "tail": tail,
        "warnings": warnings,
        "series": [round(value, 6) for value in reflectances],
        "wavelength_series": None if wavelengths is None else [round(wave, 3) for wave in wavelengths],
    }