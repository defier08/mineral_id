"""工具入参模型：只做结构、长度与数值合法性校验。"""

import math

from pydantic import BaseModel, Field, field_validator


class RecognizeImageArgs(BaseModel):
    """图片识别入参：只传本次会话内的图片编号，不传 base64。"""

    image_id: str = Field(
        ...,
        min_length=1,
        max_length=32,
        description="本次用户上传图片的编号，如 img_1、img_2；编号在用户消息里给出",
    )


class SearchMineralArgs(BaseModel):
    """矿物库关键词检索入参。"""

    query: str = Field(..., min_length=1, max_length=200)
    top_k: int = Field(3, ge=1, le=5)


class MatchPropertiesArgs(BaseModel):
    """自然语言物性匹配入参。"""

    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(3, ge=1, le=5)


class GetMineralDetailArgs(BaseModel):
    """按英文名查询矿物详情入参。"""

    name_en: str = Field(..., min_length=1, max_length=80)


class ParseSpectrumArgs(BaseModel):
    """光谱文本解析入参；text 是文件全文，不是路径。"""

    text: str = Field(
        ...,
        min_length=1,
        max_length=2_000_000,
        description="光谱文件的完整文本内容，支持逗号、制表符、分号或空格分隔",
    )
    max_points: int = Field(20000, ge=8, le=200000)


class CompareSpectrumArgs(BaseModel):
    """两条反射率曲线比对入参。"""

    spectrum_a: list[float] = Field(..., min_length=8, max_length=2048)
    spectrum_b: list[float] = Field(..., min_length=8, max_length=2048)

    @field_validator("spectrum_a", "spectrum_b")
    @classmethod
    def check_reflectance(cls, value: list[float]) -> list[float]:
        if any(not math.isfinite(x) or x < -0.05 or x > 2.0 for x in value):
            raise ValueError("反射率超出合理区间 [-0.05, 2.0]")
        return value

    @field_validator("spectrum_b")
    @classmethod
    def check_length(cls, value: list[float], info) -> list[float]:
        other = info.data.get("spectrum_a")
        if other is not None and len(other) != len(value):
            raise ValueError("两条光谱长度必须一致")
        return value
