# -*- coding: utf-8 -*-
"""输出分类错误的图片，方便人工核对。

用法:
    python show_misclassified.py
    python show_misclassified.py --config configs/baseline.yaml
"""
import argparse
import os
import shutil
import sys

import numpy as np
import torch
from torch.utils.data import DataLoader
from torchvision import datasets, transforms, models
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def load_config(config_path):
    import yaml
    if not os.path.isfile(config_path):
        sys.exit("配置文件不存在: %s" % config_path)
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    parser = argparse.ArgumentParser(description="输出分类错误的图片")
    parser.add_argument("--config", default=None, help="YAML配置文件路径")
    parser.add_argument("--model-path", default=None, help="模型权重路径（默认从配置的save_dir读取）")
    parser.add_argument("--output-dir", default=None, help="错误图片输出目录（默认save_dir/misclassified）")
    args = parser.parse_args()

    # 加载配置
    script_dir = os.path.dirname(os.path.abspath(__file__))
    experiment_root = os.path.dirname(script_dir)
    default_config = os.path.join(experiment_root, "configs", "baseline.yaml")
    config_path = args.config or default_config
    config = load_config(config_path)

    data_config = config["data"]
    model_config = config.get("model") or {}
    output_config = config.get("output") or {}

    def resolve_path(path, base):
        if path is None or os.path.isabs(path):
            return path
        return os.path.join(base, path)

    data_root = resolve_path(data_config["root"], experiment_root)
    save_dir = resolve_path(output_config.get("save_dir"), experiment_root)

    # 模型路径
    model_path = args.model_path or os.path.join(save_dir, "best_model.pth")
    if not os.path.isfile(model_path):
        sys.exit("模型文件不存在: %s" % model_path)

    # 输出目录
    output_dir = args.output_dir or os.path.join(save_dir, "misclassified")
    os.makedirs(output_dir, exist_ok=True)

    # 设备
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    image_size = int(data_config.get("img_size", 224))
    class_names_cn = config.get("classes_cn") or []

    print("配置文件: %s" % config_path)
    print("模型权重: %s" % model_path)
    print("输出目录: %s" % output_dir)
    print("设备: %s" % device)

    # 数据预处理（验证模式，不做增强）
    eval_transform = transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
    ])

    # 加载测试集
    test_dataset = datasets.ImageFolder(
        os.path.join(data_root, "test"),
        transform=eval_transform,
    )
    test_loader = DataLoader(test_dataset, batch_size=32, shuffle=False, num_workers=0)

    class_names = test_dataset.classes
    num_classes = len(class_names)
    if not class_names_cn or len(class_names_cn) != num_classes:
        class_names_cn = class_names

    print("类别(%d): %s" % (num_classes, class_names))
    print("测试集: %d 张" % len(test_dataset))

    # 构建模型
    model_name = (model_config.get("name") or "resnet18").lower()
    if model_name == "resnet18":
        model = models.resnet18(weights=None)
    elif model_name == "resnet34":
        model = models.resnet34(weights=None)
    elif model_name == "resnet50":
        model = models.resnet50(weights=None)
    else:
        sys.exit("不支持的模型: %s" % model_name)

    model.fc = torch.nn.Linear(model.fc.in_features, num_classes)
    model.load_state_dict(torch.load(model_path, map_location=device))
    model = model.to(device)
    model.eval()

    # 预测并收集错误样本
    misclassified = []  # (图片路径, 真实类别索引, 预测类别索引, 预测置信度)
    global_idx = 0

    with torch.no_grad():
        for images, labels in test_loader:
            images = images.to(device)
            outputs = model(images)
            probabilities = torch.nn.functional.softmax(outputs, dim=1)
            _, predicted = torch.max(outputs, 1)

            for i in range(len(labels)):
                true_idx = labels[i].item()
                pred_idx = predicted[i].item()
                img_path = test_dataset.samples[global_idx][0]
                conf = probabilities[i][pred_idx].item()

                if true_idx != pred_idx:
                    misclassified.append((img_path, true_idx, pred_idx, conf))
                global_idx += 1

    # 统计
    total = len(test_dataset)
    correct = total - len(misclassified)
    accuracy = correct / total * 100

    print("\n" + "=" * 60)
    print("测试集准确率: %.2f%% (%d/%d)" % (accuracy, correct, total))
    print("分类错误: %d 张" % len(misclassified))
    print("=" * 60)

    # 按错误类型统计
    error_counts = {}
    for _, true_idx, pred_idx, _ in misclassified:
        key = "%s → %s" % (class_names_cn[true_idx], class_names_cn[pred_idx])
        error_counts[key] = error_counts.get(key, 0) + 1

    print("\n错误类型统计（按数量排序）:")
    for key, count in sorted(error_counts.items(), key=lambda x: -x[1]):
        print("  %s: %d 张" % (key, count))

    # 复制错误图片到输出目录，文件名标注真实和预测类别
    print("\n正在复制错误图片到 %s ..." % output_dir)
    for img_path, true_idx, pred_idx, conf in misclassified:
        true_name = class_names_cn[true_idx]
        pred_name = class_names_cn[pred_idx]
        filename = os.path.basename(img_path)
        # 新文件名：真实类别_预测类别_置信度_原文件名
        new_name = "%s_误判为_%s_%.2f_%s" % (true_name, pred_name, conf, filename)
        dst_path = os.path.join(output_dir, new_name)
        shutil.copy2(img_path, dst_path)

    # 生成错误样本汇总表（CSV）
    csv_path = os.path.join(output_dir, "错误样本汇总.csv")
    with open(csv_path, "w", encoding="utf-8-sig") as f:
        f.write("序号,真实类别,预测类别,置信度,原文件路径\n")
        for i, (img_path, true_idx, pred_idx, conf) in enumerate(misclassified, 1):
            f.write("%d,%s,%s,%.4f,%s\n" % (
                i, class_names_cn[true_idx], class_names_cn[pred_idx], conf, img_path
            ))

    # 生成错误类型柱状图
    if error_counts:
        plt.figure(figsize=(max(10, len(error_counts) * 1.2), 6))
        keys = list(error_counts.keys())
        values = list(error_counts.values())
        # 排序
        sorted_pairs = sorted(zip(keys, values), key=lambda x: -x[1])
        keys = [p[0] for p in sorted_pairs]
        values = [p[1] for p in sorted_pairs]
        plt.bar(range(len(keys)), values, color="#C44E52")
        plt.xticks(range(len(keys)), keys, rotation=45, ha="right")
        plt.ylabel("错误数量")
        plt.title("分类错误类型统计 (共%d张错误)" % len(misclassified))
        for i, v in enumerate(values):
            plt.text(i, v + 0.3, str(v), ha="center", fontsize=10)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, "错误类型统计.png"), dpi=150)
        plt.close()

    print("\n完成！")
    print("  错误图片: %d 张 → %s" % (len(misclassified), output_dir))
    print("  汇总表: %s" % csv_path)
    print("  统计图: %s" % os.path.join(output_dir, "错误类型统计.png"))


if __name__ == "__main__":
    main()
