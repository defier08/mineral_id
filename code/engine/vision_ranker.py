"""视觉通道 — CLIP/SigLIP 零样本矿物图像排序

基于图像与矿物文本描述的相似度，对候选矿物池做精排。
当前使用 HuggingFace CLIP（轻量级，CPU可用），后续可替换为 SigLIP 2。

设计文稿 v4.0:
    Stage ③ 视觉做排序 — 在剩余候选池内精排
    SigLIP 2 (零样本，主力) + DINOv2 + kNN (零样本，备选)
    Xception (精调，40种常见矿物) + 传统 CV 特征
"""

import base64
import os
from io import BytesIO
from dataclasses import dataclass, field
from typing import Optional

# 使用 HuggingFace 镜像（中国大陆可访问）
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

import torch
from PIL import Image


try:
    from transformers import CLIPProcessor, CLIPModel
    CLIP_AVAILABLE = True       # CLIP 是否可用（依赖 transformers/torch/pillow）
except ImportError:
    CLIP_AVAILABLE = False


@dataclass
class VisionResult:
    """单条视觉排序结果"""
    name_zh: str                 # 矿物中文名
    name_en: str                 # 矿物英文名
    score: float                 # CLIP 相似度分数（通常 -1.0 ~ 1.0，越大越相似）
    model: str                   # 使用的模型名（如 openai/clip-vit-base-patch32）


@dataclass
class VisionRanker:
    """基于 CLIP 的视觉排序器"""

    model_name: str = "openai/clip-vit-base-patch32"   # HuggingFace 模型名
    device: str = "cpu"                                # 推理设备（CPU/GPU）

    def __post_init__(self):
        if not CLIP_AVAILABLE:
            raise ImportError(
                "CLIP 不可用，请安装: pip install transformers torch pillow"
            )
        self._load_model()

    def _load_model(self):
        self.processor = CLIPProcessor.from_pretrained(self.model_name)  # CLIP 预处理器
        self.model = CLIPModel.from_pretrained(self.model_name)          # CLIP 模型
        self.model.to(self.device)
        self.model.eval()                                                # 切换到推理模式

    def _encode_image(self, image: Image.Image) -> torch.Tensor:
        """将图像编码为特征向量"""
        inputs = self.processor(images=image, return_tensors="pt").to(self.device)  # 预处理输入
        with torch.no_grad():
            outputs = self.model.get_image_features(**inputs)
        # 新版 transformers 返回 BaseModelOutputWithPooling，需要取 pooler_output
        if hasattr(outputs, "pooler_output") and outputs.pooler_output is not None:
            image_features = outputs.pooler_output
        elif hasattr(outputs, "last_hidden_state"):
            # 取 CLS token（第一个）
            image_features = outputs.last_hidden_state[:, 0, :]
        else:
            image_features = outputs
        # L2 归一化，便于后续点积即余弦相似度
        return image_features / image_features.norm(dim=-1, keepdim=True)

    def _encode_text(self, texts: list[str]) -> torch.Tensor:
        """将文本描述编码为特征向量"""
        inputs = self.processor(
            text=texts,
            return_tensors="pt",
            padding=True,            # 批次内补齐到最长
            truncation=True,         # 超长截断
            max_length=77,           # CLIP 文本最大长度
        ).to(self.device)
        with torch.no_grad():
            outputs = self.model.get_text_features(**inputs)
        if hasattr(outputs, "pooler_output") and outputs.pooler_output is not None:
            text_features = outputs.pooler_output
        elif hasattr(outputs, "last_hidden_state"):
            text_features = outputs.last_hidden_state[:, 0, :]
        else:
            text_features = outputs
        return text_features / text_features.norm(dim=-1, keepdim=True)

    def rank(self, image_base64: str, minerals: list[dict]) -> list[VisionResult]:
        """对候选矿物池做视觉排序

        Parameters
        ----------
        image_base64 : str
            图片的 base64 编码字符串
        minerals : list[dict]
            候选矿物列表，每个矿物包含 name_zh, name_en, visual_prompt_en 等字段

        Returns
        -------
        list[VisionResult]
            按相似度排序的结果；失败时返回空列表
        """
        try:
            image = Image.open(BytesIO(base64.b64decode(image_base64))).convert("RGB")
        except Exception as e:  # noqa: BLE001
            # 可能的异常: binascii.Error(base64非法), PIL.UnidentifiedImageError(非图片), OSError
            raise ValueError(f"图片解码失败: {e}") from e

        if not minerals:
            return []

        try:
            image_features = self._encode_image(image)   # 图像特征向量 [1, D]

            # 为每个矿物构造文本提示词
            prompts = []
            for m in minerals:
                prompt = m.get("visual_prompt_en") or (
                    f"A photo of {m['name_en']} mineral, {m['name_zh']}, "
                    f"{m.get('luster', '')} luster, {m.get('color_typical', [''])[0]} color"
                )
                prompts.append(prompt)

            text_features = self._encode_text(prompts)   # 文本特征矩阵 [N, D]

            # 图像与所有文本的余弦相似度（已归一化，点积即余弦）
            similarities = (image_features @ text_features.T).squeeze().cpu().numpy()

            results = []
            for i, m in enumerate(minerals):
                results.append(VisionResult(
                    name_zh=m["name_zh"],
                    name_en=m["name_en"],
                    score=float(similarities[i]),
                    model=self.model_name,
                ))

            results.sort(key=lambda r: r.score, reverse=True)  # 相似度降序
            return results
        except (RuntimeError, ValueError, KeyError) as e:
            raise RuntimeError(f"视觉模型推理失败: {e}") from e


# ---- 便捷函数 ----

_ranker: Optional[VisionRanker] = None   # 全局单例（懒加载）


def get_ranker() -> VisionRanker:
    """懒加载视觉排序器"""
    global _ranker
    if _ranker is None:
        _ranker = VisionRanker()
    return _ranker


def rank_minerals(image_base64: str, minerals: list[dict]) -> list[VisionResult]:
    """便捷函数：对候选矿物做视觉排序"""
    return get_ranker().rank(image_base64, minerals)