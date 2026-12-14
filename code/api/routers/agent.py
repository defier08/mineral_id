"""ReAct Agent 路由 — POST /api/agent/chat。"""

from fastapi import APIRouter

from api.schemas import AgentChatRequest, AgentChatResponse
from api.services.agent_service import agent_chat

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/chat", response_model=AgentChatResponse)
def post_agent_chat(request: AgentChatRequest) -> AgentChatResponse:
    history = [item.model_dump() for item in request.history]
    images = [item.model_dump() for item in request.images]
    return AgentChatResponse(**agent_chat(request.query, request.user_id, history, images))
