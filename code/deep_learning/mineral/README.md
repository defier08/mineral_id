# 矿物图像分类项目

基于深度学习的矿物图像分类项目，用于学习迁移学习、模型训练与调优流程。

## 项目结构

```
<项目根>/code/deep_learning/mineral/
├── 8classes/                   # 当前主类数（train.py + baseline.yaml + _smoke.yaml）
│   ├── data/                   # 由 scripts/utils/prepare_topk.py 生成（Top-8 类，train/val/test）
│   ├── configs/
│   │   ├── baseline.yaml       # 正式训练配置（resnet18, bs=32, epochs=30）
│   │   └── _smoke.yaml         # 冒烟测试配置（2 类小数据快速验证）
│   ├── scripts/
│   │   └── train.py            # 训练入口（--config/--data-root/--save-dir）
│   └── results/                # 训练产物（按 output.save_dir 输出）
├── scripts/                    # 通用脚本（跨类数）
│   └── utils/
│       ├── check_gpu.py        # GPU/环境自检
│       └── prepare_topk.py     # 从大库抽 Top-K 类生成 8classes/data
└── README.md
```

## 数据集

### 10类（当前快速实验）
每类200张（120 train / 40 val / 40 test）

| 索引 | 英文名 | 中文名 |
|------|--------|--------|
| 0 | beryl | 绿柱石 |
| 1 | calcite | 方解石 |
| 2 | cassiterite | 锡石 |
| 3 | corundum | 刚玉 |
| 4 | gold | 自然金 |
| 5 | hematite | 赤铁矿 |
| 6 | magnetite | 磁铁矿 |
| 7 | malachite | 孔雀石 |
| 8 | pyrite | 黄铁矿 |
| 9 | quartz | 石英 |

### 20类
每类200张，包含辉银矿、阳起石、金刚石、钠长石、毒砂、绿柱石、方解石、锡石、刚玉、透辉石、自然金、赤铁矿、磁铁矿、孔雀石、微斜长石、正长石、黄铁矿、石英、自然银、黄玉

## 实验结果

### 10类实验
| 实验 | 配置 | 测试准确率 | 训练时间 |
|------|------|-----------|---------|
| 01_baseline | ResNet18 + weight_decay=1e-4 + 早停8 | **80.50%** | 12分46秒 |

### 20类实验
| 实验 | 配置 | 验证准确率 | 说明 |
|------|------|-----------|------|
| 01 | StepLR7 + 15epoch | - | 基线 |
| 02 | StepLR7 + 25epoch | - | 增加epoch |
| 03 | StepLR15 + 25epoch | - | 调整学习率调度 |
| 04 | 加强增强 + 正则化 + 早停 | - | - |
| 05 | 减弱增强 + Dropout0.3 + weight_decay | - | - |
| 06 | 无Dropout + weight_decay + 早停8 | 82.75% | 最佳配置 |
| 07 | TTA测试对比 | - | TTA提升+1.75% |

## 使用方法

### 1. 激活GPU环境
```powershell
.\.venv_gpu\Scripts\activate
```

### 2. 训练模型
```powershell
# 10类快速实验
python 10classes/scripts/train_baseline.py

# 20类训练（最佳配置v4）
python 20classes/scripts/train_v4_no_dropout.py
```


## 最佳配置（10类）
- **模型**: ResNet18（ImageNet预训练，全参数微调）
- **数据增强**: RandomResizedCrop(0.7-1.0) + 水平/垂直翻转 + 旋转30° + 颜色抖动
- **优化器**: Adam(lr=0.0001, weight_decay=1e-4)
- **学习率调度**: StepLR(step_size=7, gamma=0.1)
- **早停**: patience=8
- **批次大小**: 32
- **训练时间**: ~13分钟（GPU）

## 已知问题
1. **磁铁矿↔赤铁矿混淆**: 都是黑色金属矿物，容易混淆
2. **石英识别率低**: 石英形态多样，透明/白色特征不明显
3. **数据量小**: 每类只有120张训练图，容易过拟合

## 下一步计划
1. 在10类模型上测试TTA效果
2. 尝试ResNet50（预期+3~5%）
3. 针对混淆类做数据增强优化
4. 扩展到76类全分类
