# -*- coding: utf-8 -*-
"""
矿物图像分类 - 8类实验（ResNet18迁移学习，冻结backbone）

阶段1：冻结卷积层，只训练最后的全连接分类头
"""
import os
import time
import copy
import json

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, transforms, models
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import confusion_matrix, classification_report
import seaborn as sns

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# ==================== 1. 配置参数 ====================
# 路径
DATA_DIR = r"D:\智能体\code\deep_learning\mineral\8classes\data"
SAVE_DIR = r"D:\智能体\code\deep_learning\mineral\8classes\results\02_freeze_head"
os.makedirs(SAVE_DIR, exist_ok=True)

# 训练参数
BATCH_SIZE = 32
NUM_EPOCHS = 15
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
PATIENCE = 5  # 早停耐心值

# 模型参数
MODEL_NAME = "resnet18"
FREEZE_BACKBONE = True  # True=只训练分类头，False=全参数微调
DROPOUT = 0.0

# 训练选项
USE_AMP = True          # 混合精度训练（仅GPU生效，加速+省显存）
GRAD_CLIP = 1.0         # 梯度裁剪，0=关闭

# ImageFolder按字母顺序排列，8类顺序：
# acanthite, actinolite, adamant, cassiterite, hematite, magnetite, quartz, topaz
CLASS_CN = ['辉银矿', '阳起石', '金刚石', '锡石', '赤铁矿', '磁铁矿', '石英', '黄玉']

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
print(f"使用设备: {DEVICE}")
if DEVICE.type == 'cuda':
    print(f"GPU: {torch.cuda.get_device_name(0)}")

# ==================== 2. 数据加载 ====================
# 训练集增强
train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.7, 1.0), ratio=(0.8, 1.2)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.RandomVerticalFlip(p=0.5),
    transforms.RandomRotation(30),
    transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.1),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

# 验证/测试集：只缩放+归一化
eval_transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])

train_dataset = datasets.ImageFolder(os.path.join(DATA_DIR, 'train'), transform=train_transform)
val_dataset = datasets.ImageFolder(os.path.join(DATA_DIR, 'val'), transform=eval_transform)
test_dataset = datasets.ImageFolder(os.path.join(DATA_DIR, 'test'), transform=eval_transform)

print(f"训练集: {len(train_dataset)} 张")
print(f"验证集: {len(val_dataset)} 张")
print(f"测试集: {len(test_dataset)} 张")

# Windows下单进程更稳定，num_workers=0
train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True, num_workers=0)
val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)
test_loader = DataLoader(test_dataset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

# ==================== 3. 模型定义 ====================
if MODEL_NAME == "resnet18":
    model = models.resnet18(weights=models.ResNet18_Weights.IMAGENET1K_V1)
elif MODEL_NAME == "resnet34":
    model = models.resnet34(weights=models.ResNet34_Weights.IMAGENET1K_V1)
elif MODEL_NAME == "resnet50":
    model = models.resnet50(weights=models.ResNet50_Weights.IMAGENET1K_V1)

# 替换分类头
num_ftrs = model.fc.in_features
if DROPOUT > 0:
    model.fc = nn.Sequential(nn.Dropout(DROPOUT), nn.Linear(num_ftrs, len(CLASS_CN)))
else:
    model.fc = nn.Linear(num_ftrs, len(CLASS_CN))

# 冻结backbone
if FREEZE_BACKBONE:
    for param in model.parameters():
        param.requires_grad = False
    for param in model.fc.parameters():
        param.requires_grad = True

model = model.to(DEVICE)

# 统计参数量
trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
total_params = sum(p.numel() for p in model.parameters())
print(f"可训练参数: {trainable_params} / 总参数: {total_params} ({100*trainable_params/total_params:.1f}%)")

# ==================== 4. 损失函数和优化器 ====================
criterion = nn.CrossEntropyLoss()
optimizer = optim.Adam(
    [p for p in model.parameters() if p.requires_grad],
    lr=LEARNING_RATE,
    weight_decay=WEIGHT_DECAY,
)
scheduler = optim.lr_scheduler.StepLR(optimizer, step_size=5, gamma=0.1)

# AMP混合精度
scaler = torch.amp.GradScaler('cuda') if (USE_AMP and DEVICE.type == 'cuda') else None
use_amp = USE_AMP and DEVICE.type == 'cuda'

# ==================== 5. 训练循环 ====================
def train_model(model, criterion, optimizer, scheduler, num_epochs, patience):
    since = time.time()

    best_model_wts = copy.deepcopy(model.state_dict())
    best_acc = 0.0
    best_epoch = 0
    counter = 0  # 早停计数器

    train_losses = []
    val_losses = []
    train_accs = []
    val_accs = []

    for epoch in range(num_epochs):
        print(f'\nEpoch {epoch+1}/{num_epochs}')
        print('-' * 30)

        # ---------- 训练阶段 ----------
        model.train()
        running_loss = 0.0
        running_corrects = 0

        for inputs, labels in train_loader:
            inputs = inputs.to(DEVICE)
            labels = labels.to(DEVICE)
            optimizer.zero_grad()

            if use_amp:
                with torch.amp.autocast('cuda'):
                    outputs = model(inputs)
                    loss = criterion(outputs, labels)
                scaler.scale(loss).backward()
                if GRAD_CLIP and GRAD_CLIP > 0:
                    scaler.unscale_(optimizer)
                    torch.nn.utils.clip_grad_norm_(model.parameters(), GRAD_CLIP)
                scaler.step(optimizer)
                scaler.update()
            else:
                outputs = model(inputs)
                loss = criterion(outputs, labels)
                loss.backward()
                if GRAD_CLIP and GRAD_CLIP > 0:
                    torch.nn.utils.clip_grad_norm_(model.parameters(), GRAD_CLIP)
                optimizer.step()

            running_loss += loss.item() * inputs.size(0)
            _, preds = torch.max(outputs, 1)
            running_corrects += torch.sum(preds == labels.data)

        scheduler.step()

        epoch_loss = running_loss / len(train_dataset)
        epoch_acc = running_corrects.double() / len(train_dataset)
        train_losses.append(epoch_loss)
        train_accs.append(epoch_acc.item())
        print(f'训练 Loss: {epoch_loss:.4f}  Acc: {epoch_acc:.4f}')

        # ---------- 验证阶段 ----------
        model.eval()
        running_loss = 0.0
        running_corrects = 0

        with torch.no_grad():
            for inputs, labels in val_loader:
                inputs = inputs.to(DEVICE)
                labels = labels.to(DEVICE)

                if use_amp:
                    with torch.amp.autocast('cuda'):
                        outputs = model(inputs)
                        loss = criterion(outputs, labels)
                else:
                    outputs = model(inputs)
                    loss = criterion(outputs, labels)

                running_loss += loss.item() * inputs.size(0)
                _, preds = torch.max(outputs, 1)
                running_corrects += torch.sum(preds == labels.data)

        epoch_loss = running_loss / len(val_dataset)
        epoch_acc = running_corrects.double() / len(val_dataset)
        val_losses.append(epoch_loss)
        val_accs.append(epoch_acc.item())
        print(f'验证 Loss: {epoch_loss:.4f}  Acc: {epoch_acc:.4f}')

        # ---------- 保存最佳模型 + 早停 ----------
        if epoch_acc > best_acc:
            best_acc = epoch_acc
            best_epoch = epoch + 1
            counter = 0
            best_model_wts = copy.deepcopy(model.state_dict())
            torch.save(best_model_wts, os.path.join(SAVE_DIR, 'best_model.pth'))
            print(f'  >>> 新最佳模型! 验证准确率: {best_acc:.4f}')
        else:
            counter += 1
            print(f'  未提升 ({counter}/{patience})')

        if counter >= patience:
            print(f'\n早停触发！连续{patience}轮验证准确率未提升')
            break

    time_elapsed = time.time() - since
    print(f'\n训练完成，耗时 {time_elapsed//60:.0f}分{time_elapsed%60:.0f}秒')
    print(f'最佳验证准确率: {best_acc:.4f} (第{best_epoch}轮)')

    # 加载最佳模型
    model.load_state_dict(best_model_wts)
    return model, train_losses, val_losses, train_accs, val_accs, best_acc, best_epoch


# ==================== 6. 开始训练 ====================
model, train_losses, val_losses, train_accs, val_accs, best_acc, best_epoch = train_model(
    model, criterion, optimizer, scheduler, NUM_EPOCHS, PATIENCE
)

# ==================== 7. 测试集评估 ====================
print('\n' + '='*50)
print('测试集评估')
print('='*50)

model.eval()
all_preds = []
all_labels = []

with torch.no_grad():
    for inputs, labels in test_loader:
        inputs = inputs.to(DEVICE)
        if use_amp:
            with torch.amp.autocast('cuda'):
                outputs = model(inputs)
        else:
            outputs = model(inputs)
        _, preds = torch.max(outputs, 1)
        all_preds.extend(preds.cpu().numpy())
        all_labels.extend(labels.numpy())

all_preds = np.array(all_preds)
all_labels = np.array(all_labels)
test_acc = (all_preds == all_labels).mean() * 100
print(f'测试集准确率: {test_acc:.2f}%')

# 分类报告
report = classification_report(all_labels, all_preds, target_names=CLASS_CN, digits=4)
print('\n分类报告:')
print(report)

with open(os.path.join(SAVE_DIR, 'classification_report.txt'), 'w', encoding='utf-8') as f:
    f.write(f'测试集准确率: {test_acc:.2f}%\n\n')
    f.write(report)

# 保存训练记录
record = {
    'config': {
        'model': MODEL_NAME,
        'freeze_backbone': FREEZE_BACKBONE,
        'num_classes': len(CLASS_CN),
        'batch_size': BATCH_SIZE,
        'learning_rate': LEARNING_RATE,
        'weight_decay': WEIGHT_DECAY,
        'patience': PATIENCE,
        'use_amp': use_amp,
        'grad_clip': GRAD_CLIP,
    },
    'results': {
        'best_val_acc': float(best_acc),
        'best_epoch': best_epoch,
        'test_acc': float(test_acc),
        'total_epochs': len(train_losses),
        'trainable_params': trainable_params,
        'total_params': total_params,
    }
}
with open(os.path.join(SAVE_DIR, 'record.json'), 'w', encoding='utf-8') as f:
    json.dump(record, f, ensure_ascii=False, indent=2)

# ==================== 8. 保存结果图 ====================
# 训练曲线
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

epochs_range = range(1, len(train_losses)+1)
ax1.plot(epochs_range, train_losses, 'b-', label='训练损失', linewidth=2)
ax1.plot(epochs_range, val_losses, 'r-', label='验证损失', linewidth=2)
ax1.set_xlabel('Epoch')
ax1.set_ylabel('Loss')
ax1.set_title('训练/验证损失曲线')
ax1.legend()
ax1.grid(True, alpha=0.3)

ax2.plot(epochs_range, [a*100 for a in train_accs], 'b-', label='训练准确率', linewidth=2)
ax2.plot(epochs_range, [a*100 for a in val_accs], 'r-', label='验证准确率', linewidth=2)
ax2.set_xlabel('Epoch')
ax2.set_ylabel('准确率 (%)')
ax2.set_title('训练/验证准确率曲线')
ax2.legend()
ax2.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(os.path.join(SAVE_DIR, 'training_curves.png'), dpi=150, bbox_inches='tight')
plt.close()

# 混淆矩阵
cm = confusion_matrix(all_labels, all_preds)
plt.figure(figsize=(12, 10))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=CLASS_CN, yticklabels=CLASS_CN)
plt.title(f'混淆矩阵 (测试准确率: {test_acc:.2f}%)')
plt.xlabel('预测类别')
plt.ylabel('真实类别')
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig(os.path.join(SAVE_DIR, 'confusion_matrix.png'), dpi=150, bbox_inches='tight')
plt.close()

print(f'\n所有结果已保存到: {SAVE_DIR}')
print(f'测试准确率: {test_acc:.2f}%')
