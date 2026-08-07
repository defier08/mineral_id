"""监督分类器训练脚本 — MiniXception 40 类矿物精调

依赖: torch, numpy, PIL (无需 torchvision/transformers)
数据: data_integration/work/integrated_manifest.csv
输出: engine/saved/mini_xception_best.pth + engine/saved/mini_xception.onnx

用法:
    python code/engine/train_supervised.py
"""

import sys
import os
import csv
import math
import time
import json
import random
from pathlib import Path
from collections import Counter

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from PIL import Image, ImageOps, ImageEnhance, ImageFilter

# 将 code 目录加入 path
CODE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE_ROOT))

from engine.xception_mini import MiniXception, count_parameters

# ═══════════════════════════════════════════════════════════════
# 配置
# ═══════════════════════════════════════════════════════════════

MANIFEST_PATH = CODE_ROOT / "data_integration" / "work" / "integrated_manifest.csv"
SAVE_DIR = CODE_ROOT / "engine" / "saved"
SAVE_DIR.mkdir(parents=True, exist_ok=True)

# 训练超参
NUM_CLASSES = 40                # 精调 40 种常见矿物
IMAGE_SIZE = 160                # 输入分辨率（CPU 优化）
BATCH_SIZE = 32                 # 批大小
NUM_EPOCHS = 50                 # 最大训练轮数（传 --quick 则只跑 5 轮）
LR_INIT = 1e-3                  # 初始学习率
LR_PATIENCE = 7                 # 学习率衰减耐心
LR_FACTOR = 0.5                 # 学习率衰减因子
EARLY_STOP_PATIENCE = 15        # 早停耐心
LABEL_SMOOTHING = 0.1           # 标签平滑
WEIGHT_DECAY = 1e-4             # 权重衰减

# 设备
DEVICE = torch.device("cpu")
if torch.cuda.is_available():
    DEVICE = torch.device("cuda")
    print(f"[GPU] {torch.cuda.get_device_name(0)}")

RANDOM_SEED = 42
random.seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
torch.manual_seed(RANDOM_SEED)


# ═══════════════════════════════════════════════════════════════
# 数据增强（纯 PIL，不依赖 torchvision）
# ═══════════════════════════════════════════════════════════════

class PilTransforms:
    """训练时用 PIL 做数据增强，推理时只做 resize + normalize"""

    def __init__(self, size: int, is_train: bool = True):
        self.size = size
        self.is_train = is_train

    def __call__(self, pil_img: Image.Image) -> torch.Tensor:
        w, h = pil_img.size
        # 保证最小边不小于 size
        if min(w, h) < self.size:
            scale = self.size / min(w, h)
            pil_img = pil_img.resize(
                (max(self.size, int(w * scale)), max(self.size, int(h * scale))),
                Image.BICUBIC,
            )
            w, h = pil_img.size

        if self.is_train:
            # 随机裁剪 + 随机水平翻转 + 颜色抖动
            pil_img = self._random_sized_crop(pil_img)
            if random.random() < 0.5:
                pil_img = ImageOps.mirror(pil_img)
            pil_img = self._color_jitter(pil_img)
        else:
            # 中心裁剪
            pil_img = self._center_crop(pil_img)

        pil_img = pil_img.resize((self.size, self.size), Image.BICUBIC)

        # 转 tensor + ImageNet 归一化
        arr = np.array(pil_img, dtype=np.float32) / 255.0       # [0, 1]
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        arr = (arr - mean) / std                                # HWC, 归一化
        return torch.from_numpy(arr).permute(2, 0, 1)           # CHW

    def _random_sized_crop(self, img: Image.Image) -> Image.Image:
        """面积 60-100% 的随机裁剪"""
        w, h = img.size
        area_ratio = random.uniform(0.6, 1.0)
        new_w = int(w * math.sqrt(area_ratio))
        new_h = int(h * math.sqrt(area_ratio))
        x1 = random.randint(0, w - new_w) if w > new_w else 0
        y1 = random.randint(0, h - new_h) if h > new_h else 0
        return img.crop((x1, y1, x1 + new_w, y1 + new_h))

    def _center_crop(self, img: Image.Image) -> Image.Image:
        w, h = img.size
        sz = min(w, h)
        x1 = (w - sz) // 2
        y1 = (h - sz) // 2
        return img.crop((x1, y1, x1 + sz, y1 + sz))

    def _color_jitter(self, img: Image.Image) -> Image.Image:
        """亮度 ±20%，对比度 ±20%，饱和度 ±20%，色相 ±5%"""
        if random.random() < 0.5:
            factor = random.uniform(0.8, 1.2)
            img = ImageEnhance.Brightness(img).enhance(factor)
        if random.random() < 0.5:
            factor = random.uniform(0.8, 1.2)
            img = ImageEnhance.Contrast(img).enhance(factor)
        if random.random() < 0.5:
            factor = random.uniform(0.8, 1.2)
            img = ImageEnhance.Color(img).enhance(factor)
        return img


# ═══════════════════════════════════════════════════════════════
# Dataset
# ═══════════════════════════════════════════════════════════════

class MineralDataset(Dataset):
    """从 integrated_manifest.csv 读取矿物图片"""

    def __init__(self, samples: list[dict], class_to_idx: dict[str, int], size: int,
                 is_train: bool = True):
        self.samples = samples            # [{"filepath":..., "name_en":...}, ...]
        self.class_to_idx = class_to_idx
        self.transform = PilTransforms(size, is_train)

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        s = self.samples[idx]
        try:
            img = Image.open(s["filepath"]).convert("RGB")
        except Exception:
            # 损坏图片 → 返回灰图
            img = Image.new("RGB", (IMAGE_SIZE, IMAGE_SIZE), (128, 128, 128))
        label = self.class_to_idx[s["name_en"]]
        return self.transform(img), label


# ═══════════════════════════════════════════════════════════════
# 数据准备
# ═══════════════════════════════════════════════════════════════

def load_manifest(path: Path) -> list[dict]:
    """读取 CSV manifest，返回行字典列表"""
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def prepare_datasets(manifest_path: Path, num_classes: int):
    """筛选 Top-K 类，构建类索引，切分 train/val/test"""
    all_rows = load_manifest(manifest_path)
    print(f"Manifest 总行数: {len(all_rows)}")

    # 按 split 分类
    by_split = {"train": [], "val": [], "test": []}
    for r in all_rows:
        if r["split"] in by_split:
            by_split[r["split"]].append(r)

    for k, v in by_split.items():
        print(f"  {k}: {len(v)} 条")

    # 统计训练集每类样本数，选 Top-K
    train_counts = Counter(r["name_en"] for r in by_split["train"] if r["name_en"] != "unknown")
    top_classes = [cls for cls, _ in train_counts.most_common(num_classes)]
    class_to_idx = {cls: i for i, cls in enumerate(top_classes)}
    print(f"\nTop-{num_classes} 类: {top_classes[:5]}...{top_classes[-3:]}")

    # 只保留 Top-K 类的样本
    def filter_keep(samples):
        return [s for s in samples if s["name_en"] in class_to_idx]

    train_samples = filter_keep(by_split["train"])
    val_samples = filter_keep(by_split["val"])
    test_samples = filter_keep(by_split["test"])

    # 过滤后统计
    train_counts_f = Counter(s["name_en"] for s in train_samples)
    print(f"\n过滤后 train: {len(train_samples)} 条, {len(train_counts_f)} 类")
    print(f"最少: {min(train_counts_f.values())}, 最多: {max(train_counts_f.values())}")

    # 构造 Dataset
    train_ds = MineralDataset(train_samples, class_to_idx, IMAGE_SIZE, is_train=True)
    val_ds = MineralDataset(val_samples, class_to_idx, IMAGE_SIZE, is_train=False)
    test_ds = MineralDataset(test_samples, class_to_idx, IMAGE_SIZE, is_train=False)

    train_dl = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True,
                          num_workers=0, pin_memory=False, drop_last=True)
    val_dl = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False,
                        num_workers=0, pin_memory=False)
    test_dl = DataLoader(test_ds, batch_size=BATCH_SIZE, shuffle=False,
                         num_workers=0, pin_memory=False)

    return train_dl, val_dl, test_dl, class_to_idx


# ═══════════════════════════════════════════════════════════════
# 训练
# ═══════════════════════════════════════════════════════════════

@torch.no_grad()
def evaluate(model: nn.Module, dataloader: DataLoader) -> dict:
    """评估准确率 + 损失"""
    model.eval()
    total, correct, total_loss = 0, 0, 0.0
    criterion = nn.CrossEntropyLoss()
    for images, labels in dataloader:
        images, labels = images.to(DEVICE), labels.to(DEVICE)
        outputs = model(images)
        total_loss += criterion(outputs, labels).item() * images.size(0)
        _, preds = outputs.max(1)
        correct += preds.eq(labels).sum().item()
        total += images.size(0)
    model.train()
    return {"acc": correct / max(total, 1), "loss": total_loss / max(total, 1)}


def train(num_epochs: int = NUM_EPOCHS):
    # ── 数据 ──
    print("=" * 60)
    print("加载数据...")
    train_dl, val_dl, test_dl, class_to_idx = prepare_datasets(MANIFEST_PATH, NUM_CLASSES)
    idx_to_class = {v: k for k, v in class_to_idx.items()}

    # 保存类映射
    mapping_path = SAVE_DIR / "class_mapping.json"
    with open(mapping_path, "w", encoding="utf-8") as f:
        json.dump({"class_to_idx": class_to_idx, "idx_to_class": idx_to_class,
                   "num_classes": NUM_CLASSES, "image_size": IMAGE_SIZE},
                  f, ensure_ascii=False, indent=2)
    print(f"类映射已保存: {mapping_path}")

    # ── 模型 ──
    model = MiniXception(num_classes=NUM_CLASSES).to(DEVICE)
    print(f"\n模型参数量: {count_parameters(model):,}")

    # ── 损失 + 优化器 + 调度器 ──
    criterion = nn.CrossEntropyLoss(label_smoothing=LABEL_SMOOTHING)
    optimizer = optim.Adam(model.parameters(), lr=LR_INIT, weight_decay=WEIGHT_DECAY)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=LR_FACTOR, patience=LR_PATIENCE
    )

    # ── 训练循环 ──
    best_val_acc = 0.0
    best_epoch = 0
    patience_counter = 0
    history = {"train_acc": [], "val_acc": [], "train_loss": [], "val_loss": []}

    print(f"\n{'='*60}")
    print(f"开始训练 | 设备: {DEVICE} | {NUM_CLASSES}类 | {IMAGE_SIZE}x{IMAGE_SIZE}")
    print(f"BATCH={BATCH_SIZE} EPOCHS={NUM_EPOCHS} LR={LR_INIT} LS={LABEL_SMOOTHING}")
    print(f"{'='*60}")

    for epoch in range(1, num_epochs + 1):
        model.train()
        epoch_start = time.time()
        train_loss = 0.0
        correct = 0
        total = 0

        for batch_idx, (images, labels) in enumerate(train_dl):
            images, labels = images.to(DEVICE), labels.to(DEVICE)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            train_loss += loss.item() * images.size(0)
            _, preds = outputs.max(1)
            correct += preds.eq(labels).sum().item()
            total += images.size(0)

            # 进度条（简易版，不依赖 tqdm）
            if (batch_idx + 1) % 50 == 0 or batch_idx == len(train_dl) - 1:
                pct = 100 * (batch_idx + 1) / len(train_dl)
                print(f"\r  epoch {epoch:3d} [{batch_idx+1:4d}/{len(train_dl):4d} {pct:3.0f}%] "
                      f"loss={loss.item():.4f}", end="", flush=True)

        train_acc = correct / max(total, 1)
        train_loss_avg = train_loss / max(total, 1)

        # 验证
        val_metrics = evaluate(model, val_dl)
        val_acc = val_metrics["acc"]
        val_loss_avg = val_metrics["loss"]
        elapsed = time.time() - epoch_start

        # 更新学习率
        scheduler.step(val_acc)
        current_lr = optimizer.param_groups[0]["lr"]

        # 记录
        history["train_acc"].append(train_acc)
        history["val_acc"].append(val_acc)
        history["train_loss"].append(train_loss_avg)
        history["val_loss"].append(val_loss_avg)

        # 打印
        star = "  *" if val_acc > best_val_acc else ""
        print(f"\r  epoch {epoch:3d} | {elapsed:4.0f}s | "
              f"train_acc={train_acc:.4f} | val_acc={val_acc:.4f} | "
              f"loss={train_loss_avg:.4f}/{val_loss_avg:.4f} | lr={current_lr:.2e}{star}")

        # 保存最佳
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            best_epoch = epoch
            patience_counter = 0
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "val_acc": val_acc,
                "class_to_idx": class_to_idx,
            }, SAVE_DIR / "mini_xception_best.pth")
            print(f"    [BEST] 模型已保存 (val_acc={val_acc:.4f})")
        else:
            patience_counter += 1

        # 早停
        if patience_counter >= EARLY_STOP_PATIENCE:
            print(f"\n早停于 epoch {epoch}，连续 {EARLY_STOP_PATIENCE} 轮未提升")
            break

    print(f"\n{'='*60}")
    print(f"训练结束 | best_val_acc={best_val_acc:.4f} @ epoch {best_epoch}")

    # ── 最终测试 ──
    checkpoint = torch.load(SAVE_DIR / "mini_xception_best.pth", map_location=DEVICE, weights_only=False)
    model.load_state_dict(checkpoint["model_state_dict"])
    test_metrics = evaluate(model, test_dl)
    print(f"\n最终测试集: acc={test_metrics['acc']:.4f} loss={test_metrics['loss']:.4f}")

    # 保存 history
    with open(SAVE_DIR / "training_history.json", "w") as f:
        json.dump(history, f, indent=2)

    # ── 导出 ONNX / TorchScript ──
    print(f"\n导出模型...")
    model.eval()
    dummy = torch.randn(1, 3, IMAGE_SIZE, IMAGE_SIZE, device=DEVICE)

    # 尝试 ONNX
    onnx_path = SAVE_DIR / "mini_xception.onnx"
    onnx_ok = False
    try:
        torch.onnx.export(
            model, dummy, str(onnx_path),
            input_names=["image"], output_names=["logits"],
            dynamic_axes={"image": {0: "batch"}, "logits": {0: "batch"}},
            opset_version=14,
        )
        onnx_ok = True
        print(f"[OK] ONNX: {onnx_path} ({onnx_path.stat().st_size / 1024:.0f} KB)")
    except Exception as e:
        print(f"[WARN] ONNX 导出失败: {e}")

    # 降级到 TorchScript
    if not onnx_ok:
        try:
            ts_path = SAVE_DIR / "mini_xception.pt"
            traced = torch.jit.trace(model, dummy)
            traced.save(str(ts_path))
            print(f"[OK] TorchScript: {ts_path} ({ts_path.stat().st_size / 1024:.0f} KB)")
        except Exception as e2:
            print(f"[WARN] TorchScript 也失败: {e2}")
            print(f"      推理将使用 .pth 权重文件")

    return model, class_to_idx


if __name__ == "__main__":
    import sys
    # 支持 --quick 参数（快速验证 5 轮）和 --epochs=N
    num_epochs = NUM_EPOCHS
    for arg in sys.argv[1:]:
        if arg == "--quick":
            num_epochs = min(num_epochs, 5)
            print(f"[QUICK MODE] 快速验证模式\n")
        elif arg.startswith("--epochs="):
            num_epochs = int(arg.split("=")[1])
    train(num_epochs)
