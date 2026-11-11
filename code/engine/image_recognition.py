"""图片识别扩展点 — 预留给用户自训练模型。

当前不加载任何模型：占位行为是明确返回「未启用」，前端据此提示图片已附加、
识别能力待接入，不会伪造识别结果。接入自训练模型时只需实现
ImageRecognizer.predict()，并让 get_image_recognizer() 返回该实例，
路由层与前后端协议都不用改。
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class ImagePrediction:
    """单条图片识别结果。"""

    label: str
    confidence: float


@dataclass
class ImageRecognitionResult:
    """一次图片识别的输出。"""

    available: bool
    predictions: list[ImagePrediction]
    message: str


class ImageRecognizer(Protocol):
    """自训练模型适配器需要满足的接口。"""

    def predict(self, image: bytes) -> list[ImagePrediction]:
        """识别一张图片，返回按置信度降序的候选标签。

        参数:
            image: 图片原始字节（jpeg/png）。
        返回:
            ImagePrediction 列表；无法判断时返回空列表。
        """
        ...


def get_image_recognizer() -> ImageRecognizer | None:
    """返回当前注册的图片识别器。

    返回:
        已接入自训练模型时返回其适配器；尚未接入时返回 None。
        接入方式：在本模块构造模型实例并返回，无需改动其它文件。
    """
    return None


def recognize(images: list[bytes]) -> ImageRecognitionResult:
    """对一批图片做识别。

    参数:
        images: 图片原始字节列表；空列表表示这条消息没有可用附件。
    返回:
        ImageRecognitionResult。没有附件或模型未接入时 available=False、
        predictions 为空，message 说明具体原因；接入模型后返回各图的预测标签。
    """
    if not images:
        return ImageRecognitionResult(False, [], "未附加图片")

    recognizer = get_image_recognizer()
    if recognizer is None:
        return ImageRecognitionResult(False, [], "图片识别模型尚未接入")

    predictions = [item for image in images for item in recognizer.predict(image)]
    return ImageRecognitionResult(True, predictions, "")
