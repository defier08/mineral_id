"""图片识别扩展点 — 已接入自训练 Xception 8 分类模型（实验15）。

模型放在独立目录 D:\\DH\\projects\\矿物智能体-图像\\图片识别，以 FastAPI 服务
（api/api.py）形式运行在本地端口 8010。本模块只做轻量 HTTP 适配：

- 不引入 torch/timm 依赖，mineral_id 的虚拟环境保持干净；
- 识别服务不可达时降级为 available=False，问答主链路不受影响；
- 期望 8 类闭集：辉银矿/阳起石/金刚石/锡石/赤铁矿/磁铁矿/石英/黄玉。

环境变量：
    MINERAL_RECOGNIZER_URL   识别服务地址，默认 http://127.0.0.1:8010
    MINERAL_RECOGNIZER_AUTO  设为 0 关闭 FastSAM 自动取框（改用整图回退）
"""

import json
import os
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass

RECOGNIZER_URL = os.environ.get("MINERAL_RECOGNIZER_URL", "http://127.0.0.1:8010").rstrip("/")
# 自动取框比整图回退慢约 1 秒，但对带背景的实拍图更稳，默认开启
USE_AUTO_BOX = os.environ.get("MINERAL_RECOGNIZER_AUTO", "1") != "0"
HEALTH_TIMEOUT = 1.5
PREDICT_TIMEOUT = 60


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


class HttpImageRecognizer:
    """通过本地 HTTP 服务调用自训练分类模型。

    服务端口径由 `/predict` 的 `auto` 参数决定：开启时用 FastSAM 自动取框
    （≈79.6%），关闭时整图回退（视为已裁剪图，≈84.7% 干净口径）。
    """

    def __init__(self, base_url: str, auto_box: bool) -> None:
        self.base_url = base_url
        self.auto_box = auto_box

    # 以 multipart/form-data 上传一张图片并解析 JSON 响应。
    #
    # 参数:
    #     path: 服务端路径，如 `/predict`。
    #     image: 图片字节。
    #     fields: 附加的表单字段（字符串值）。
    # 返回:
    #     服务端 JSON 对象；HTTP 或解析失败时抛出异常。
    def _post_multipart(self, path: str, image: bytes, fields: dict[str, str] | None = None) -> dict:
        boundary = uuid.uuid4().hex
        chunks: list[bytes] = []
        for name, value in (fields or {}).items():
            chunks.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
            )
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
            f'filename="upload.jpg"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()
        )
        chunks.append(image)
        chunks.append(f"\r\n--{boundary}--\r\n".encode())

        request = urllib.request.Request(
            self.base_url + path,
            data=b"".join(chunks),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        with urllib.request.urlopen(request, timeout=PREDICT_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))

    # 识别一张图片，返回单条最高置信结果。
    #
    # 参数:
    #     image: 图片原始字节。
    # 返回:
    #     含一个 ImagePrediction 的列表；服务端报错或未给出类别时返回空列表。
    def predict(self, image: bytes) -> list[ImagePrediction]:
        try:
            payload = self._post_multipart(
                "/predict", image, {"auto": "true" if self.auto_box else "false"}
            )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return []

        label = payload.get("pred_cn") or payload.get("pred_en") or ""
        if not label or payload.get("error"):
            return []
        return [ImagePrediction(label=label, confidence=float(payload.get("confidence") or 0.0))]


# 探测识别服务是否在运行。
#
# 参数:
#     base_url: 服务根地址。
# 返回:
#     `/health` 在 1.5 秒内返回 200 时为 True。
def _service_alive(base_url: str) -> bool:
    try:
        with urllib.request.urlopen(base_url + "/health", timeout=HEALTH_TIMEOUT) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


_recognizer: HttpImageRecognizer | None = None


# 返回当前注册的图片识别器。
#
# 返回:
#     识别服务可达时返回适配器实例（进程内复用，只探测一次健康检查）；
#     不可达时返回 None，由 `recognize()` 说明原因。
def get_image_recognizer() -> HttpImageRecognizer | None:
    global _recognizer
    if _recognizer is None:
        if not _service_alive(RECOGNIZER_URL):
            return None
        _recognizer = HttpImageRecognizer(RECOGNIZER_URL, USE_AUTO_BOX)
    return _recognizer


# 对一批图片做识别。
#
# 参数:
#     images: 图片原始字节列表；空列表表示这条消息没有可用附件。
# 返回:
#     ImageRecognitionResult。没有附件或服务未启动时 available=False、
#     predictions 为空，message 说明具体原因；识别成功时返回各图的最高置信标签。
def recognize(images: list[bytes]) -> ImageRecognitionResult:
    if not images:
        return ImageRecognitionResult(False, [], "未附加图片")

    recognizer = get_image_recognizer()
    if recognizer is None:
        return ImageRecognitionResult(False, [], f"图片识别服务未启动（{RECOGNIZER_URL}）")

    predictions = [item for image in images for item in recognizer.predict(image)]
    if not predictions:
        return ImageRecognitionResult(False, [], "图片识别服务无响应")

    labels = "、".join(f"{item.label}（{item.confidence:.0%}）" for item in predictions[:3])
    return ImageRecognitionResult(True, predictions, f"识别为 {labels}")
