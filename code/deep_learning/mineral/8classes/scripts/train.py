# -*- coding: utf-8 -*-
"""8 类矿物分类 - 通用训练脚本（配置驱动）。

所有超参数都在 YAML 配置文件里，脚本本身不含任何实验参数。
新增实验 = 复制一份 yaml 改参数，不需要动脚本。

用法:
    python train.py                              # 默认 configs/baseline.yaml
    python train.py --config configs/exp02.yaml  # 指定实验配置
    python train.py --config configs/exp02.yaml --data-root <路径>   # 覆盖数据目录
"""
import argparse
import copy
import json
import os
import random
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, transforms, models
import matplotlib

matplotlib.use("Agg")  # 无显示环境下也能保存图片
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, classification_report
import yaml

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False


# ------------------------------ 配置与工具 ------------------------------
def load_config(path):
    if not os.path.isfile(path):
        sys.exit("配置文件不存在: %s" % path)
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


# ------------------------------ 数据增强 ------------------------------
def build_train_transform(aug, img_size):
    ops = []
    crop = aug.get("random_resized_crop") or {}
    if crop.get("enabled"):
        ops.append(
            transforms.RandomResizedCrop(
                img_size,
                scale=tuple(crop.get("scale", [0.7, 1.0])),
                ratio=tuple(crop.get("ratio", [0.8, 1.2])),
            )
        )
    else:
        ops.append(transforms.Resize((img_size, img_size)))

    if aug.get("horizontal_flip"):
        ops.append(transforms.RandomHorizontalFlip(p=aug["horizontal_flip"]))
    if aug.get("vertical_flip"):
        ops.append(transforms.RandomVerticalFlip(p=aug["vertical_flip"]))
    if aug.get("rotation"):
        ops.append(transforms.RandomRotation(aug["rotation"]))

    cj = aug.get("color_jitter") or {}
    if cj:
        ops.append(
            transforms.ColorJitter(
                brightness=cj.get("brightness", 0),
                contrast=cj.get("contrast", 0),
                saturation=cj.get("saturation", 0),
                hue=cj.get("hue", 0),
            )
        )

    ops.append(transforms.ToTensor())
    ops.append(transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]))

    re_ = aug.get("random_erasing") or {}
    if re_.get("enabled"):
        ops.append(transforms.RandomErasing(p=re_.get("p", 0.3)))

    return transforms.Compose(ops)


def build_val_transform(img_size):
    return transforms.Compose(
        [
            transforms.Resize((img_size, img_size)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )


class SafeImageFolder(datasets.ImageFolder):
    """加载失败时自动重试，仍失败则回退为纯黑图（保留正确标签），避免单张坏图中断整个训练。"""

    def __init__(self, root, transform=None, img_size=224):
        super().__init__(root, transform=transform)
        self._img_size = img_size

    def __getitem__(self, index):
        for _ in range(3):
            try:
                return super().__getitem__(index)
            except Exception:
                continue
        return torch.zeros(3, self._img_size, self._img_size), self.targets[index]


# ------------------------------ 模型 ------------------------------
def _make_head(in_features, num_classes, dropout):
    if dropout and dropout > 0:
        return nn.Sequential(nn.Dropout(dropout), nn.Linear(in_features, num_classes))
    return nn.Linear(in_features, num_classes)


def build_model(mcfg, num_classes, device):
    name = (mcfg.get("name") or "resnet18").lower()
    pretrained = bool(mcfg.get("pretrained", True))
    dropout = float(mcfg.get("dropout", 0.0) or 0.0)

    if name == "resnet18":
        weights = models.ResNet18_Weights.IMAGENET1K_V1 if pretrained else None
        model = models.resnet18(weights=weights)
    elif name == "resnet34":
        weights = models.ResNet34_Weights.IMAGENET1K_V1 if pretrained else None
        model = models.resnet34(weights=weights)
    elif name == "resnet50":
        weights = models.ResNet50_Weights.IMAGENET1K_V1 if pretrained else None
        model = models.resnet50(weights=weights)
    else:
        sys.exit("暂不支持的模型: %s（可用 resnet18 / resnet34 / resnet50）" % name)

    model.fc = _make_head(model.fc.in_features, num_classes, dropout)

    if mcfg.get("freeze_backbone"):
        for p in model.parameters():
            p.requires_grad = False
        for p in model.fc.parameters():
            p.requires_grad = True

    return model.to(device)


def build_optimizer(tcfg, model):
    name = (tcfg.get("optimizer") or "adam").lower()
    lr = float(tcfg.get("lr", 1e-4))
    wd = float(tcfg.get("weight_decay", 0.0))
    params = [p for p in model.parameters() if p.requires_grad]
    if name == "adam":
        return optim.Adam(params, lr=lr, weight_decay=wd)
    if name == "adamw":
        return optim.AdamW(params, lr=lr, weight_decay=wd)
    if name == "sgd":
        return optim.SGD(params, lr=lr, momentum=0.9, weight_decay=wd)
    sys.exit("暂不支持的优化器: %s（可用 adam / adamw / sgd）" % name)


def build_scheduler(tcfg, optimizer):
    name = (tcfg.get("scheduler") or "none").lower()
    if name == "steplr":
        return optim.lr_scheduler.StepLR(
            optimizer,
            step_size=int(tcfg.get("step_size", 7)),
            gamma=float(tcfg.get("gamma", 0.1)),
        )
    if name == "cosine":
        return optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=int(tcfg.get("epochs", 30))
        )
    if name == "plateau":
        return optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode="max", factor=0.1, patience=int(tcfg.get("lr_patience", 3))
        )
    return None


def pick_device(cfg_device, cli_device=None):
    """auto = 有 CUDA 就用 CUDA，否则 CPU；也可用配置或 --device 强制指定 cuda/cpu。"""
    want = (cli_device or cfg_device or "auto").lower()
    if want == "cpu":
        return torch.device("cpu")
    if torch.cuda.is_available():
        return torch.device("cuda")
    if want not in ("auto", ""):
        print("警告: 指定 device=%s 但 CUDA 不可用，回退 CPU" % want)
    return torch.device("cpu")


# ------------------------------ 训练 / 验证 ------------------------------
def run_epoch(model, loader, criterion, optimizer, device, train=True):
    model.train(train)
    running_loss, correct, total = 0.0, 0, 0
    ctx = torch.enable_grad() if train else torch.no_grad()
    with ctx:
        for inputs, labels in loader:
            inputs, labels = inputs.to(device), labels.to(device)
            if train:
                optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            if train:
                loss.backward()
                optimizer.step()
            running_loss += loss.item() * inputs.size(0)
            _, pred = torch.max(outputs, 1)
            total += labels.size(0)
            correct += (pred == labels).sum().item()
    return running_loss / max(total, 1), correct / max(total, 1)


def main():
    ap = argparse.ArgumentParser(description="配置驱动的矿物分类训练")
    ap.add_argument("--config", default=None, help="YAML 配置文件路径")
    ap.add_argument("--data-root", default=None, help="覆盖配置中的 data.root")
    ap.add_argument("--save-dir", default=None, help="覆盖配置中的 output.save_dir")
    ap.add_argument("--device", default=None, help="覆盖配置中的 device（auto/cuda/cpu）")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)  # 8classes/ 根目录，基于脚本位置推导，不依赖绝对路径
    default_cfg = os.path.join(root, "configs", "baseline.yaml")
    cfg_path = args.config or default_cfg
    cfg = load_config(cfg_path)

    def _resolve(p, base):
        """相对路径基于 base(8classes 根) 解析；绝对路径或 None 原样返回。"""
        return p if p is None or os.path.isabs(p) else os.path.join(base, p)

    dcfg = cfg["data"]
    mcfg = cfg.get("model") or {}
    tcfg = cfg["train"]
    acfg = cfg.get("augment") or {}
    ocfg = cfg.get("output") or {}

    data_root = _resolve(args.data_root or dcfg["root"], root)
    save_dir = _resolve(args.save_dir or ocfg.get("save_dir"), root)
    if not save_dir:
        sys.exit("配置里缺少 output.save_dir")
    os.makedirs(save_dir, exist_ok=True)

    set_seed(int(cfg.get("seed", 42)))
    device = pick_device(cfg.get("device"), args.device)
    img_size = int(dcfg.get("img_size", 224))
    if device.type == "cuda":
        print("GPU: %s (显存 %.2f GB)" % (torch.cuda.get_device_name(0), torch.cuda.mem_get_info()[1] / 1e9))

    print("=" * 60)
    print("配置文件: %s" % cfg_path)
    print("设备: %s | 图像尺寸: %d" % (device, img_size))
    print("=" * 60)

    train_ds = SafeImageFolder(
        os.path.join(data_root, "train"), transform=build_train_transform(acfg, img_size), img_size=img_size
    )
    val_ds = SafeImageFolder(
        os.path.join(data_root, "val"), transform=build_val_transform(img_size), img_size=img_size
    )
    test_ds = SafeImageFolder(
        os.path.join(data_root, "test"), transform=build_val_transform(img_size), img_size=img_size
    )

    num_classes = len(train_ds.classes)
    class_names = list(train_ds.classes)
    classes_cn = cfg.get("classes_cn") or class_names
    if len(classes_cn) != num_classes:
        print("警告: classes_cn 数量(%d) 与数据类别数(%d) 不符，改用目录名" % (len(classes_cn), num_classes))
        classes_cn = class_names

    print("类别(%d): %s" % (num_classes, class_names))
    print("中文名: %s" % classes_cn)
    print("训练集 %d / 验证集 %d / 测试集 %d" % (len(train_ds), len(val_ds), len(test_ds)))

    nw = int(dcfg.get("num_workers", 0))
    if nw <= 0:
        # 0 / 负数 = 自动：Windows 下多进程加载易因 spawn 报错，保持 0；
        # Linux/Mac 用多进程并行读图（≤4 进程，避免吃满 CPU）。
        nw = 0 if sys.platform == "win32" else min(4, os.cpu_count() or 1)
    pin = bool(dcfg.get("pin_memory", False)) and device.type == "cuda"
    bs = int(tcfg["batch_size"])
    train_loader = DataLoader(train_ds, batch_size=bs, shuffle=True, num_workers=nw, pin_memory=pin)
    val_loader = DataLoader(val_ds, batch_size=bs, shuffle=False, num_workers=nw, pin_memory=pin)
    test_loader = DataLoader(test_ds, batch_size=bs, shuffle=False, num_workers=nw, pin_memory=pin)

    model = build_model(mcfg, num_classes, device)
    criterion = nn.CrossEntropyLoss()
    optimizer = build_optimizer(tcfg, model)
    scheduler = build_scheduler(tcfg, optimizer)

    epochs = int(tcfg.get("epochs", 30))
    es = tcfg.get("early_stopping") or {}
    es_on = bool(es.get("enabled", False))
    patience = int(es.get("patience", 8))

    best_acc, best_epoch, best_wts, counter = 0.0, 0, None, 0
    hist = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": []}
    t0 = time.time()

    for ep in range(1, epochs + 1):
        try:
            tr_l, tr_a = run_epoch(model, train_loader, criterion, optimizer, device, True)
            va_l, va_a = run_epoch(model, val_loader, criterion, None, device, False)
        except RuntimeError as e:
            msg = str(e).lower()
            if "out of memory" in msg or "memory allocation" in msg or "cuda error" in msg:
                if device.type == "cuda":
                    torch.cuda.empty_cache()
                print("\n[显存不足] %s" % e)
                print("建议: 调小 train.batch_size（如 8 或 16）或 data.img_size（如 160），或设 device: cpu")
                sys.exit(1)
            raise
        hist["train_loss"].append(tr_l)
        hist["train_acc"].append(tr_a)
        hist["val_loss"].append(va_l)
        hist["val_acc"].append(va_a)

        if va_a > best_acc:
            best_acc, best_epoch, counter = va_a, ep, 0
            best_wts = copy.deepcopy(model.state_dict())
            torch.save(best_wts, os.path.join(save_dir, "best_model.pth"))
            flag = "  *best*"
        else:
            counter += 1
            flag = "  (%d/%d)" % (counter, patience)

        if scheduler is not None:
            if isinstance(scheduler, optim.lr_scheduler.ReduceLROnPlateau):
                scheduler.step(va_a)
            else:
                scheduler.step()

        print(
            "Epoch %2d/%d  train_loss=%.4f acc=%.4f | val_loss=%.4f acc=%.4f | best=%.4f%s  %.0fs"
            % (ep, epochs, tr_l, tr_a, va_l, va_a, best_acc, flag, time.time() - t0)
        )

        if es_on and counter >= patience:
            print("早停触发：连续 %d 轮验证准确率未提升" % patience)
            break

    model.load_state_dict(best_wts)

    # ------------------------------ 测试评估 ------------------------------
    model.eval()
    all_pred, all_label = [], []
    with torch.no_grad():
        for inputs, labels in test_loader:
            inputs = inputs.to(device)
            out = model(inputs)
            all_pred.extend(out.argmax(1).cpu().numpy())
            all_label.extend(labels.numpy())
    all_pred = np.array(all_pred)
    all_label = np.array(all_label)
    test_acc = float((all_pred == all_label).mean())

    report = classification_report(all_label, all_pred, target_names=classes_cn, digits=4)
    print("\n测试集准确率: %.2f%%" % (test_acc * 100))
    print(report)

    with open(os.path.join(save_dir, "classification_report.txt"), "w", encoding="utf-8") as f:
        f.write("测试集准确率: %.2f%%\n\n" % (test_acc * 100))
        f.write(report)

    record = {
        "config_file": os.path.basename(cfg_path),
        "config": cfg,
        "results": {
            "num_classes": num_classes,
            "classes": class_names,
            "best_val_acc": round(best_acc, 4),
            "best_epoch": best_epoch,
            "epochs_trained": len(hist["train_loss"]),
            "test_acc": round(test_acc * 100, 2),
        },
    }
    with open(os.path.join(save_dir, "record.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)

    # ------------------------------ 结果图 ------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    eps = range(1, len(hist["train_loss"]) + 1)
    ax1.plot(eps, hist["train_loss"], "b-", label="训练损失")
    ax1.plot(eps, hist["val_loss"], "r-", label="验证损失")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Loss")
    ax1.set_title("损失曲线")
    ax1.legend()
    ax1.grid(alpha=0.3)
    ax2.plot(eps, [a * 100 for a in hist["train_acc"]], "b-", label="训练准确率")
    ax2.plot(eps, [a * 100 for a in hist["val_acc"]], "r-", label="验证准确率")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("准确率 (%)")
    ax2.set_title("准确率曲线")
    ax2.legend()
    ax2.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, "training_curves.png"), dpi=150)
    plt.close()

    cm = confusion_matrix(all_label, all_pred)
    plt.figure(figsize=(9, 7))
    sns.heatmap(
        cm, annot=True, fmt="d", cmap="Blues", xticklabels=classes_cn, yticklabels=classes_cn
    )
    plt.title("混淆矩阵 (测试准确率: %.2f%%)" % (test_acc * 100))
    plt.xlabel("预测类别")
    plt.ylabel("真实类别")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, "confusion_matrix.png"), dpi=150)
    plt.close()

    print("结果已保存到: %s" % save_dir)


if __name__ == "__main__":
    main()
