"""
矿物图片数据集整合 — 公共工具模块
- 感知哈希 (pHash) 去重
- 图片校验与格式归一化
- 路径辅助
"""
import csv
import hashlib
import json
import os
import struct
import sys
from io import BytesIO
from pathlib import Path
from typing import Optional

# Windows 控制台 UTF-8 兼容
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import numpy as np
from PIL import Image, UnidentifiedImageError
from scipy.fft import dct

# ── 路径常量 ────────────────────────────────────────────
DATA_ROOT = Path(r"D:\智能体\data\MineralDataSet")
BIGLIB_DIR = DATA_ROOT / "Minerals_2023"
GEMSTONES_DIR = DATA_ROOT / "Gemstones Images"
MINERAL_IDENT_DIR = DATA_ROOT / "Minerals Identification Dataset"
ROCK_DIR = DATA_ROOT / "Rock Classification Dataset"
DIAMOND_DIR = DATA_ROOT / "Natural Diamonds (Prices + Images)"
CRAWL_DIR = DATA_ROOT / "矿物图片爬取"

WORK_DIR = Path(__file__).resolve().parent / "work"
WORK_DIR.mkdir(parents=True, exist_ok=True)

# 支持的图片后缀 → 统一转为 .jpg
IMG_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".jfif", ".bmp", ".mpo", ".tiff", ".tif"}
EXT_NORMALIZE = {".jpeg": ".jpg", ".webp": ".jpg", ".jfif": ".jpg", ".bmp": ".jpg", ".mpo": ".jpg", ".tiff": ".jpg", ".tif": ".jpg"}


# ── pHash 实现 ──────────────────────────────────────────
def _dct_hash(image: Image.Image, hash_size: int = 8) -> str:
    """对 PIL Image 做 DCT 感知哈希，返回 hex 字符串。"""
    img = image.convert("L").resize((hash_size * 4, hash_size * 4), Image.LANCZOS)
    pixels = np.array(img, dtype=np.float32)
    dct_coeff = dct(dct(pixels, axis=0), axis=1)
    dct_low = dct_coeff[:hash_size, :hash_size]
    med = np.median(dct_low)
    bits = (dct_low > med).flatten()
    # 转为 hex
    hex_str = ""
    for i in range(0, len(bits), 4):
        nibble = int(bits[i]) << 3 | int(bits[i + 1]) << 2 | int(bits[i + 2]) << 1 | int(bits[i + 3])
        hex_str += format(nibble, "x")
    return hex_str


def compute_phash(filepath: Path) -> Optional[str]:
    """返回文件的 pHash hex 字符串；失败返回 None。"""
    try:
        img = Image.open(filepath)
        return _dct_hash(img)
    except Exception:
        return None


# ── 图片校验 ────────────────────────────────────────────
def validate_image(filepath: Path) -> dict:
    """
    校验图片完整性；返回 {valid, width, height, fmt, filepath}。
    损坏/打不开的图 valid=False。
    """
    result = {"valid": False, "width": 0, "height": 0, "fmt": "", "filepath": str(filepath)}
    try:
        with Image.open(filepath) as img:
            img.verify()
        # verify() 后需重新打开才能读尺寸
        with Image.open(filepath) as img:
            result["width"], result["height"] = img.size
            result["fmt"] = (img.format or "").lower()
        result["valid"] = True
    except Exception:
        pass
    return result


def safe_convert_to_jpg(filepath: Path) -> Optional[Path]:
    """
    将非 .jpg 的图片转为 JPEG 保存（覆盖或新建），
    返回新的 .jpg 路径；失败返回 None。
    """
    suffix = filepath.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return filepath

    jpg_path = filepath.with_suffix(".jpg")
    try:
        with Image.open(filepath) as img:
            if img.mode in ("RGBA", "P", "LA"):
                img = img.convert("RGB")
            img.save(jpg_path, "JPEG", quality=92)
        return jpg_path
    except Exception:
        return None


# ── CSV 工具 ────────────────────────────────────────────
def read_csv_rows(path: Path):
    """生成器：逐行产出 csv.DictReader 行。"""
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            yield row


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]):
    """写入 CSV 文件（覆盖）。"""
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


# ── 通用路径搜索 ────────────────────────────────────────
def find_image_by_id(biglib_data_dir: Path, mineral_id: str) -> Optional[Path]:
    """
    根据大库 id（如 '1_10'）在 data/*/*/<id>/ 下找图片文件。
    每个 id 文件夹下可能有 1-2 张图（id.jpg 或相机原名.JPG）。
    返回找到的第一个有效图片路径。
    """
    # 遍历 data/**/<id>/
    for root, dirs, _ in os.walk(biglib_data_dir):
        if os.path.basename(root) == mineral_id:
            for f in sorted(os.listdir(root)):
                fpath = Path(root) / f
                if fpath.suffix.lower() in IMG_EXTENSIONS:
                    return fpath
    return None


def resolve_biglib_path(relative_path: str, biglib_dir: Path = BIGLIB_DIR) -> Optional[Path]:
    """
    根据 merged_minerals_98.csv 里的 path 字段（如 data/1_syst/00000/1_10/1_10.jpg）
    解析为本地绝对路径。同时检查文件是否存在。
    """
    full = biglib_dir / relative_path
    if full.exists():
        return full
    return None


# ── 简单文件 MD5（去严格重复） ──────────────────────────
def file_md5(filepath: Path) -> str:
    """返回文件 MD5 hex。"""
    h = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()
