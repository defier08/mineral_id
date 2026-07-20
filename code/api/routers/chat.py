"""聊天路由 — /api/chat（SSE 流式），支持 RAG 数据库检索 + 视觉通道"""

import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from api.schemas import ChatRequest
from api.services.chat_service import (
    MINERAL_EXPERT_SYSTEM,
    build_context_prompt,
    build_ollama_messages,
    run_vision_channel,
    search_minerals,
    ollama_stream,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("")
def post_chat(req: ChatRequest):
    """多轮流式聊天 — SSE 返回逐 token 内容

    响应格式: text/event-stream
    事件类型:
      - context: 检索到的参考矿物数据（RAG）
      - vision: 视觉通道排序结果（如果用户上传了图片）
      - message: 流式回复内容
      - error: 错误信息
      - done: 结束标记
    """
    if not req.messages:
        raise HTTPException(status_code=400, detail="消息列表不能为空")

    # 获取最新一条用户消息用于检索
    last_user_msg = ""                    # 最新用户文本消息
    last_user_image = None                # 最新用户图片（base64）
    for m in reversed(req.messages):
        if m.role == "user":
            last_user_msg = m.content
            last_user_image = m.image
            break

    # 从数据库检索相关矿物（RAG）
    try:
        retrieved_minerals = search_minerals(last_user_msg, top_k=5)  # 检索到的参考矿物列表
        context_text = build_context_prompt(retrieved_minerals)       # 注入 LLM 的上下文文本
    except Exception as e:  # noqa: BLE001
        # RAG 检索失败 → 降级到无上下文，不让整个请求挂掉
        retrieved_minerals = []
        context_text = "（数据库检索失败，请基于通用矿物学知识回答）"

    # 视觉通道 — 如果用户上传了图片，用 CLIP 做零样本排序
    vision_result = None                  # 视觉通道结果字典
    if last_user_image:
        try:
            vision_result = run_vision_channel(last_user_image, top_k=5)
            if vision_result["success"]:
                # 把视觉排序结果追加到上下文
                context_text = vision_result["context_text"] + "\n" + context_text
        except Exception as e:  # noqa: BLE001
            # 视觉通道异常 → 降级，不让整个请求挂掉
            vision_result = {
                "success": False,
                "ranked": [],
                "error": f"视觉通道异常: {e}",
            }

    # 构造 system prompt，注入检索上下文 + 视觉分析结果
    system_base = req.system or MINERAL_EXPERT_SYSTEM          # 基础系统提示
    system_with_context = system_base.replace("{{CONTEXT}}", context_text)  # 注入上下文后的系统提示

    # 构造 Ollama messages（图片不传给 LLM）
    req_messages_list = [m.model_dump() for m in req.messages]  # 消息字典列表
    messages = build_ollama_messages(req_messages_list, system_with_context)  # Ollama 输入消息

    def event_generator():
        try:
            # 先发送检索到的参考矿物（供前端展示）
            context_payload = json.dumps({
                "type": "context",
                "minerals": [
                    {
                        "name_zh": m.get("name_zh", ""),
                        "name_en": m.get("name_en", ""),
                        "formula": m.get("formula", ""),
                        "mineral_class": m.get("mineral_class", ""),
                        "crystal_system": m.get("crystal_system", ""),
                        "hardness_min": m.get("hardness_min"),
                        "hardness_max": m.get("hardness_max"),
                        "streak": m.get("streak", ""),
                        "luster": m.get("luster", ""),
                    }
                    for m in retrieved_minerals
                ],
                "keywords_used": [],
            }, ensure_ascii=False)
            yield f"event: context\ndata: {context_payload}\n\n"

            # 发送视觉通道排序结果（如果用户上传了图片）
            if vision_result is not None:
                vision_payload = json.dumps({
                    "type": "vision",
                    "success": vision_result["success"],
                    "ranked": vision_result["ranked"],
                    "error": vision_result["error"],
                }, ensure_ascii=False)
                yield f"event: vision\ndata: {vision_payload}\n\n"

            # 流式发送回复内容
            for token in ollama_stream(messages):
                payload = json.dumps({"type": "message", "content": token}, ensure_ascii=False)
                yield f"event: message\ndata: {payload}\n\n"

            # 结束标记
            done_payload = json.dumps({"type": "done"}, ensure_ascii=False)
            yield f"event: done\ndata: {done_payload}\n\n"

        except ConnectionError as e:
            err = json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False)
            yield f"event: error\ndata: {err}\n\n"
        except Exception as e:  # noqa: BLE001
            err = json.dumps({"type": "error", "message": f"聊天失败: {e}"}, ensure_ascii=False)
            yield f"event: error\ndata: {err}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",       # 禁用缓存（流式响应）
            "Connection": "keep-alive",         # 保持连接
            "X-Accel-Buffering": "no",          # Nginx 禁用缓冲
        },
    )
