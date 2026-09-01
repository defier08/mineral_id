# 矿物图像分类项目

基于深度学习的矿物图像分类，用于学习**迁移学习 + 模型训练/调优**全流程。当前主实验为 **8 类（Top-8）**分类：`train.py` 以 YAML 配置驱动，新增实验只需复制一份 yaml 改参数，无需改动脚本。

## 项目结构

```
<项目根>/code/deep_learning/mineral/
├── 8classes/                   # 当前主类数（train.py + baseline.yaml + _smoke.yaml）
│   ├── data/                   # 由 scripts/utils/prepare_topk.py 生成（Top-8 类，train/val/test）
│   ├── configs/
│   │   ├── baseline.yaml       # 正式训练配置（resnet18, bs=32, epochs=30）
│   │   └── _smoke.yaml         # 冒烟测试配置（2 类小数据快速验证）
│   ├── scripts/
│   │   └── train.py            # 训练入口（--config/--data-root/--save-dir/--device）
│   └── results/                # 训练产物（按 output.save_dir 输出）
├── scripts/                    # 通用脚本（跨类数）
│   └── utils/
│       ├── check_gpu.py        # GPU/环境自检
│       └── prepare_topk.py     # 从大库抽 Top-K 类生成 8classes/data
└── README.md
```

## 环境

- Python 虚拟环境：`.venv_gpu`（含 torch / torchvision 等 GPU 依赖）。
- 激活：
  ```powershell
  .\.venv_gpu\Scripts\activate
  ```
- 依赖未就绪时，先运行 `python scripts/utils/check_gpu.py` 自检 GPU 与关键库是否可用。

## 数据集

由 `scripts/utils/prepare_topk.py` 从大库（`D:\智能体\data\data_collection_classify\mineral\processed\images\species`）抽取**样本量最多的 Top-K 类**自动构建，按 `0.6 / 0.2 / 0.2` 划分 train/val/test。

- 当前 `--topk 8 --per-class 500` → **8 类、每类约 500 张（train 300 / val 100 / test 100），共约 4000 张**。
- `train.py` 用 `ImageFolder` 按**目录名字母序**映射类别索引，`baseline.yaml` 的 `classes_cn` 已与之对应。

| 索引 | 目录名 | 中文名 |
|------|--------|--------|
| 0 | acanthite | 辉银矿 |
| 1 | actinolite | 阳起石 |
| 2 | adamant | 金刚石 |
| 3 | cassiterite | 锡石 |
| 4 | hematite | 赤铁矿 |
| 5 | magnetite | 磁铁矿 |
| 6 | quartz | 石英 |
| 7 | topaz | 黄玉 |

重新生成数据：

```powershell
python scripts/utils/prepare_topk.py --topk 8 --per-class 500
# 仅预览不落盘：追加 --dry-run
# 换类数（如 12 / 20 类）：改 --topk
```

## 使用方法

```powershell
# 1. 激活环境
.\.venv_gpu\Scripts\activate

# 2. （首次）准备数据，已存在可跳过
python scripts/utils/prepare_topk.py --topk 8 --per-class 500

# 3. 训练（默认 baseline.yaml）
python 8classes/scripts/train.py --config 8classes/configs/baseline.yaml

# 4. 冒烟测试：2 类小数据、1 个 epoch，快速验证整条管道
python 8classes/scripts/train.py --config 8classes/configs/_smoke.yaml
```

常用覆盖参数：

- `--data-root <路径>`：覆盖数据目录
- `--save-dir <路径>`：覆盖结果输出目录
- `--device auto|cuda|cpu`：指定设备

## 配置说明

所有超参集中在 yaml，`train.py` 本身不含实验参数。新增实验 = 复制一份 yaml 改名、调整参数、运行时用 `--config` 指定。

**`baseline.yaml`（阶段1：冻结backbone，只训练分类头）**

- 模型：`resnet18`（ImageNet 预训练，`freeze_backbone=true`，仅训练最后的 fc 层 ~5K 参数）
- 数据：`img_size=224`，`num_workers=0`（Windows 下单进程）
- 训练：`batch_size=32`，`epochs=15`，`Adam(lr=1e-3, weight_decay=1e-4)`
- 调度：`StepLR(step_size=5, gamma=0.1)`
- 早停：`patience=5`
- 增强：`RandomResizedCrop(0.7–1.0)` + 随机水平/垂直翻转(0.5) + 旋转 30° + 颜色抖动
- 输出：`results/02_freeze_head`

> 两阶段训练策略：阶段1冻结backbone快速适配分类头 → 阶段2解冻backbone用更小学习率全参数微调。

**`_smoke.yaml`（冒烟测试）**

- 仅 `辉银矿 / 石英` 2 类，`batch_size=8`，`epochs=1`，早停关闭
- 数据目录 `_smoke_data`、输出 `_smoke_out`，用于快速验证管道是否跑通

## 训练输出

结果按 `output.save_dir` 写入（`8classes/results/01_baseline/`）：

- `best_model.pth`：验证集最佳权重
- `classification_report.txt`：测试集逐类精确率/召回率/F1
- `record.json`：本次实验的配置与指标摘要
- `training_curves.png`：训练/验证损失与准确率曲线
- `confusion_matrix.png`：测试集混淆矩阵

## 实验结果

8 类实验尚处起点，**尚未跑过正式训练**。运行 `train.py --config baseline.yaml` 后，测试准确率、混淆矩阵、曲线会自动写入 `8classes/results/02_freeze_head/`，回填本表即可。

| 实验 | 配置 | 测试准确率 | 备注 |
|------|------|-----------|------|
| 02_freeze_head | baseline.yaml（冻结backbone） | - | 待运行 |

## 已知风险与下一步

- **黑色金属矿物易混淆**：磁铁矿(magnetite) ↔ 赤铁矿(hematite) 同为深色金属矿物，是已知的高混淆风险对，训练后可重点看混淆矩阵。
- **石英形态多样**：石英(quartz) 透明/白色、形态差异大，可能识别偏弱。
- 下一步：
  1. 跑通 `01_baseline`（resnet18）正式训练；
  2. 对比 `resnet34 / resnet50` backbone；
  3. 针对易混淆对做数据增强/过采样；
  4. 如需更多类，改 `prepare_topk.py --topk` 重抽（如 12 / 20 类）。
