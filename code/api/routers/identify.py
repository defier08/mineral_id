"""识别路由 — POST /api/identify"""

from fastapi import APIRouter, HTTPException

from api.schemas import IdentifyRequest, IdentifyResponse
from api.services.identification_service import has_input, identify

router = APIRouter(prefix="/api/identify", tags=["identify"])


@router.post("", response_model=IdentifyResponse)
def post_identify(request: IdentifyRequest) -> IdentifyResponse:
    """按物理性质与自然语言描述做规则匹配。

    参数:
        request: 统一识别请求，description 与 properties 至少提供一项。
    返回:
        IdentifyResponse，含按得分降序的候选列表、LLM 提取结果与解读文本。
    抛出:
        HTTPException 400：两项输入都为空，没有可匹配的信息。
    """
    if not has_input(request):
        raise HTTPException(status_code=400, detail="请填写物理性质或输入一段描述")

    return identify(request)
