"""轻量 Xception — 深度可分离卷积 + 残差连接
纯 PyTorch 实现，无需 torchvision。
针对 CPU 训练优化，参数量约 3.2M（原版 23M）。
"""

import torch
import torch.nn as nn


class SeparableConv2d(nn.Module):
    """深度可分离卷积 = Depthwise + Pointwise"""
    def __init__(self, in_ch: int, out_ch: int, kernel_size: int = 3,
                 stride: int = 1, padding: int = 1):
        super().__init__()
        self.depthwise = nn.Conv2d(
            in_ch, in_ch, kernel_size, stride, padding,
            groups=in_ch, bias=False
        )
        self.pointwise = nn.Conv2d(in_ch, out_ch, 1, bias=False)

    def forward(self, x):
        return self.pointwise(self.depthwise(x))


class ConvBNReLU(nn.Sequential):
    """Conv2d → BatchNorm → ReLU 三件套"""
    def __init__(self, in_ch: int, out_ch: int, kernel_size: int = 3,
                 stride: int = 1, padding: int = 1, separable: bool = False):
        if separable:
            conv = SeparableConv2d(in_ch, out_ch, kernel_size, stride, padding)
        else:
            conv = nn.Conv2d(in_ch, out_ch, kernel_size, stride, padding, bias=False)
        super().__init__(
            conv,
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
        )


class XceptionBlock(nn.Module):
    """Xception 模块：两个 depthwise separable conv + 残差连接"""
    def __init__(self, in_ch: int, out_ch: int, stride: int = 1):
        super().__init__()
        self.conv1 = SeparableConv2d(in_ch, out_ch, 3, stride, 1)
        self.bn1 = nn.BatchNorm2d(out_ch)
        self.conv2 = SeparableConv2d(out_ch, out_ch, 3, 1, 1)
        self.bn2 = nn.BatchNorm2d(out_ch)
        self.relu = nn.ReLU(inplace=True)

        # 当 stride ≠ 1 或通道数变化时，跳跃连接需要 1×1 卷积对齐
        self.skip = nn.Sequential()
        if stride != 1 or in_ch != out_ch:
            self.skip = nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 1, stride, bias=False),
                nn.BatchNorm2d(out_ch),
            )

    def forward(self, x):
        identity = self.skip(x)
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out += identity
        return self.relu(out)


class MiniXception(nn.Module):
    """轻量 Xception 分类器（~3.2M 参数，CPU 友好）

    架构：
      Stem       →  1/2 分辨率，32→64 通道
      Entry Flow →  3 个 XceptionBlock，逐步降采样
      Middle Flow → 4 个 XceptionBlock（等分辨率）
      Exit Flow  →  2 个 SeparableConv + 降采样
      Head       →  GlobalAvgPool → FC(num_classes)

    Parameters
    ----------
    num_classes : int
        分类类别数（默认 40）
    input_channels : int
        输入通道数（默认 3, RGB）
    """

    def __init__(self, num_classes: int = 40, input_channels: int = 3):
        super().__init__()

        # ── Stem ──────────────────────────────────────
        # 输入: [B, 3, H, W] → [B, 64, H/2, W/2]
        self.stem = nn.Sequential(
            ConvBNReLU(input_channels, 32, 3, stride=2, padding=1),
            ConvBNReLU(32, 64, 3, stride=1, padding=1),
        )

        # ── Entry Flow ────────────────────────────────
        # [B, 64, H/2, W/2] → [B, 256, H/8, W/8]
        self.entry = nn.Sequential(
            XceptionBlock(64, 128, stride=2),     # → H/4, W/4
            XceptionBlock(128, 256, stride=2),    # → H/8, W/8
            XceptionBlock(256, 256, stride=1),    # → H/8, W/8 (加深不降采样)
        )

        # ── Middle Flow ──────────────────────────────
        # [B, 256, H/8, W/8] → [B, 256, H/8, W/8]（纯特征提取，不降采样）
        self.middle = nn.Sequential(
            XceptionBlock(256, 256),
            XceptionBlock(256, 256),
            XceptionBlock(256, 256),
            XceptionBlock(256, 256),
        )

        # ── Exit Flow ─────────────────────────────────
        # [B, 256, H/8, W/8] → [B, 512, H/16, W/16]
        self.exit_flow = nn.Sequential(
            XceptionBlock(256, 384, stride=1),
            SeparableConv2d(384, 512, 3, stride=2, padding=1),
            nn.BatchNorm2d(512),
            nn.ReLU(inplace=True),
            SeparableConv2d(512, 512, 3, stride=1, padding=1),
            nn.BatchNorm2d(512),
            nn.ReLU(inplace=True),
        )

        # ── Classification Head ───────────────────────
        self.gap = nn.AdaptiveAvgPool2d(1)        # → [B, 512, 1, 1]
        self.dropout = nn.Dropout(0.3)
        self.fc = nn.Linear(512, num_classes)

        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                nn.init.kaiming_normal_(m.weight, mode='fan_out', nonlinearity='relu')
            elif isinstance(m, nn.BatchNorm2d):
                nn.init.constant_(m.weight, 1)
                nn.init.constant_(m.bias, 0)
            elif isinstance(m, nn.Linear):
                nn.init.normal_(m.weight, 0, 0.01)
                nn.init.constant_(m.bias, 0)

    def forward(self, x):
        x = self.stem(x)
        x = self.entry(x)
        x = self.middle(x)
        x = self.exit_flow(x)
        x = self.gap(x)
        x = torch.flatten(x, 1)
        x = self.dropout(x)
        return self.fc(x)


def count_parameters(model: nn.Module) -> int:
    """统计模型参数总量"""
    return sum(p.numel() for p in model.parameters())


if __name__ == "__main__":
    model = MiniXception(num_classes=40)
    print(f"参数量: {count_parameters(model):,}")
    x = torch.randn(1, 3, 160, 160)
    y = model(x)
    print(f"输入: {x.shape} → 输出: {y.shape}")
