"""监督精排模块 — Xception 精调 40 类矿物分类器

用法:
    ranker = SupervisedRanker()
    scores = ranker.rank(image_path, ["quartz", "calcite", "pyrite"])
    # -> {"quartz": 0.82, "calcite": 0.15, "pyrite": 0.03}
"""

import json
from pathlib import Path
from typing import Optional

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

from engine.xception_mini import MiniXception

SAVE_DIR = Path(__file__).resolve().parent / "saved"
DEFAULT_MODEL = SAVE_DIR / "mini_xception_best.pth"
DEFAULT_MAPPING = SAVE_DIR / "class_mapping.json"


class SupervisedRanker:
    """监督精排器

    加载训练好的 MiniXception 模型，对候选矿物列表按模型置信度排序。
    仅覆盖 Top-40 常见矿物，超出范围的候选返回 0.0 分数。

    Parameters
    ----------
    model_path : Path | None
        模型权重文件路径
    mapping_path : Path | None
        类映射 JSON 文件路径
    device : str
        推理设备 ("cpu" / "cuda")
    """

    def __init__(self, model_path: Path = None,
                 mapping_path: Path = None,
                 device: str = "cpu"):
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL
        self.mapping_path = Path(mapping_path) if mapping_path else DEFAULT_MAPPING
        self.device = torch.device(device)

        self.model: Optional[nn.Module] = None
        self.class_to_idx: dict[str, int] = {}
        self.idx_to_class: dict[int, str] = {}
        self.num_classes: int = 0
        self.image_size: int = 160

        self._load()

    def _load(self):
        """加载模型权重与类映射"""
        # 加载映射
        if self.mapping_path.exists():
            with open(self.mapping_path, "r", encoding="utf-8") as f:
                mapping = json.load(f)
                self.class_to_idx = mapping["class_to_idx"]
                self.idx_to_class = {int(k): v for k, v in mapping["idx_to_class"].items()}
                self.num_classes = mapping.get("num_classes", 40)
                self.image_size = mapping.get("image_size", 160)
        else:
            raise FileNotFoundError(f"类映射不存在: {self.mapping_path}")

        # 加载模型
        self.model = MiniXception(num_classes=self.num_classes).to(self.device)
        if self.model_path.exists():
            ckpt = torch.load(self.model_path, map_location=self.device, weights_only=False)
            if "model_state_dict" in ckpt:
                self.model.load_state_dict(ckpt["model_state_dict"])
            else:
                self.model.load_state_dict(ckpt)
            self.model.eval()
            print(f"[SupervisedRanker] 已加载 {self.num_classes} 类模型: {self.model_path.name}")
        else:
            raise FileNotFoundError(f"模型权重不存在: {self.model_path}")

    def _preprocess(self, image_path: str) -> torch.Tensor:
        """图像预处理：resize → normalize → tensor"""
        img = Image.open(image_path).convert("RGB")
        return self._tensor_from_pil(img)

    def _preprocess_pil(self, img: Image.Image) -> torch.Tensor:
        """从 PIL Image 直接预处理"""
        return self._tensor_from_pil(img.convert("RGB"))

    def _tensor_from_pil(self, img: Image.Image) -> torch.Tensor:
        """PIL Image → normalized tensor"""
        img = img.resize((self.image_size, self.image_size), Image.BICUBIC)

        arr = np.array(img, dtype=np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        arr = (arr - mean) / std

        return torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).to(self.device)

    @torch.no_grad()
    def score(self, image, is_path: bool = True) -> dict[str, float]:
        """对图片做全 40 类打分

        Parameters
        ----------
        image : str | PIL.Image.Image
            图片路径或 PIL Image 对象
        is_path : bool
            True 表示 image 是文件路径，False 表示是 PIL Image

        Returns
        -------
        dict[str, float]
            {mineral_name: softmax_probability} 仅包含已知 40 类
        """
        if is_path:
            tensor = self._preprocess(image)
        else:
            tensor = self._preprocess_pil(image)
        logits = self.model(tensor)                              # [1, num_classes]
        probs = torch.softmax(logits, dim=1).cpu().numpy()[0]    # [num_classes]

        return {self.idx_to_class[i]: float(probs[i]) for i in range(self.num_classes)}

    @torch.no_grad()
    def rank(self, image, candidates: list[str], is_path: bool = True) -> dict[str, float]:
        """对候选列表排序打分

        仅对在 40 类覆盖范围内的候选给出模型置信度，超出范围返回 0.0。

        Parameters
        ----------
        image : str | PIL.Image.Image
            图片路径或 PIL Image 对象
        candidates : list[str]
            候选矿物英文名列表
        is_path : bool
            True 表示 image 是文件路径，False 表示是 PIL Image

        Returns
        -------
        dict[str, float]
            {candidate_name: confidence}，按置信度降序
        """
        all_scores = self.score(image, is_path=is_path)
        result = {}
        for name in candidates:
            result[name] = all_scores.get(name, 0.0)

        return dict(sorted(result.items(), key=lambda x: -x[1]))


def test_ranker():
    """快速自检"""
    ranker = SupervisedRanker()
    # 用一张训练集图片测试
    import csv
    manifest = r"d:\智能体\code\data_integration\work\integrated_manifest.csv"
    with open(manifest, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    test_row = rows[0]
    img_path = test_row["filepath"]
    true_label = test_row["name_en"]

    print(f"\n测试图片: {Path(img_path).name}")
    print(f"真实标签: {true_label}")
    print(f"图片存在: {Path(img_path).exists()}")

    candidates = ["quartz", "calcite", "pyrite", "hematite", "magnetite",
                  "fluorite", "gold", "graphite", "gypsum", "talc"]
    scores = ranker.rank(img_path, candidates)
    print(f"\n候选打分:")
    for name, score in scores.items():
        print(f"  {name:<15s}: {score:.4f}")


if __name__ == "__main__":
    test_ranker()
