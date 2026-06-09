"""REST API 路由。"""

import logging
import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from config.settings import reload_settings, settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["education"])


class SubmitAnswerRequest(BaseModel):
    learner_id: str
    knowledge_id: str
    is_correct: bool
    time_spent_seconds: float = 0
    session_id: str | None = None


class AskQuestionRequest(BaseModel):
    learner_id: str
    knowledge_id: str
    question: str
    session_id: str | None = None


class SendMessageRequest(BaseModel):
    learner_id: str
    message: str
    knowledge_id: str = "general"
    session_id: str | None = None


class RequestHintRequest(BaseModel):
    learner_id: str
    knowledge_id: str
    session_id: str | None = None


class CreateSessionRequest(BaseModel):
    learner_id: str
    knowledge_id: str


def _serialize_event(event):
    return {
        "id": event.id,
        "type": event.type.value,
        "source": event.source,
        "data": event.data,
    }


def _get_orchestrator(request: Request):
    """安全获取orchestrator，未初始化时抛出HTTP异常。"""
    orch = getattr(request.app.state, "orchestrator", None)
    if orch is None:
        raise HTTPException(status_code=503, detail="Agent orchestrator not initialized")
    return orch


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "multi-agent-education", "agents": 5}


@router.post("/submit")
async def submit_answer(req: SubmitAnswerRequest, request: Request):
    """学生提交答题结果。"""
    orch = _get_orchestrator(request)
    try:
        events = await orch.submit_answer(
            req.learner_id, req.knowledge_id, req.is_correct, req.time_spent_seconds, req.session_id
        )
        return {
            "status": "processed",
            "events_triggered": len(events),
            "events": [_serialize_event(e) for e in events[-10:]],
        }
    except Exception:
        logger.exception("Error in submit_answer for learner %s", req.learner_id)
        raise HTTPException(status_code=500, detail="Failed to process submission")


@router.post("/question")
async def ask_question(req: AskQuestionRequest, request: Request):
    """学生提问。"""
    orch = _get_orchestrator(request)
    try:
        events = await orch.ask_question(req.learner_id, req.knowledge_id, req.question, req.session_id)
        return {
            "status": "processed",
            "events_triggered": len(events),
            "events": [_serialize_event(e) for e in events[-10:]],
        }
    except Exception:
        logger.exception("Error in ask_question for learner %s", req.learner_id)
        raise HTTPException(status_code=500, detail="Failed to process question")


@router.post("/message")
async def send_message(req: SendMessageRequest, request: Request):
    """学生发送消息（对话）。"""
    orch = _get_orchestrator(request)
    try:
        events = await orch.send_message(req.learner_id, req.message, req.knowledge_id, req.session_id)
        return {
            "status": "processed",
            "events_triggered": len(events),
            "events": [_serialize_event(e) for e in events[-10:]],
        }
    except Exception:
        logger.exception("Error in send_message for learner %s", req.learner_id)
        raise HTTPException(status_code=500, detail="Failed to process message")


@router.post("/hint")
async def request_hint(req: RequestHintRequest, request: Request):
    """学生主动请求提示。"""
    orch = _get_orchestrator(request)
    try:
        events = await orch.request_hint(req.learner_id, req.knowledge_id, req.session_id)
        return {
            "status": "processed",
            "events_triggered": len(events),
            "events": [_serialize_event(e) for e in events[-10:]],
        }
    except Exception:
        logger.exception("Error in request_hint for learner %s", req.learner_id)
        raise HTTPException(status_code=500, detail="Failed to request hint")


@router.get("/progress/{learner_id}")
async def get_progress(learner_id: str, request: Request):
    """获取学生学习进度。"""
    orch = _get_orchestrator(request)
    return await orch.get_learner_progress_async(learner_id)


@router.get("/conversations/{learner_id}")
async def list_conversations(learner_id: str, request: Request):
    """获取学习者所有历史学习会话。"""
    orch = _get_orchestrator(request)
    return {"sessions": await orch.list_learning_sessions(learner_id)}


@router.post("/conversations")
async def create_conversation(req: CreateSessionRequest, request: Request):
    """创建一轮新的学习会话。"""
    orch = _get_orchestrator(request)
    return await orch.create_learning_session(req.learner_id, req.knowledge_id)


@router.get("/conversations/{learner_id}/{session_id}")
async def get_conversation(learner_id: str, session_id: str, request: Request):
    """获取单个学习会话详情，用于回放并继续对话。"""
    orch = _get_orchestrator(request)
    try:
        return await orch.get_learning_session(learner_id, session_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Conversation not found")


@router.delete("/conversations/{learner_id}")
async def clear_conversations(learner_id: str, request: Request):
    """清空学习者的所有本地学习记录。"""
    orch = _get_orchestrator(request)
    await orch.clear_learning_records(learner_id)
    return {"status": "ok", "message": "学习记录已清空"}


@router.get("/knowledge-graph")
async def get_knowledge_graph(request: Request):
    """获取知识图谱结构。"""
    orch = _get_orchestrator(request)
    graph = orch.curriculum.knowledge_graph
    return {
        "nodes": [
            {
                "id": n.id,
                "name": n.name,
                "difficulty": n.difficulty,
                "prerequisites": n.prerequisites,
                "tags": n.tags,
            }
            for n in graph.nodes.values()
        ],
        "learning_order": graph.topological_sort(),
    }


# ─── LLM 配置 API ───


class LLMConfigRequest(BaseModel):
    provider: str = "openai"
    api_key: str = ""
    base_url: str = ""
    model: str = ""


@router.get("/settings/llm")
async def get_llm_config():
    provider = settings.llm_provider
    if provider == "minimax":
        return {
            "provider": "minimax",
            "base_url": settings.minimax_base_url,
            "model": settings.minimax_model,
            "has_api_key": bool(settings.minimax_api_key),
        }

    return {
        "provider": provider,
        "base_url": settings.openai_base_url,
        "model": settings.openai_model,
        "has_api_key": bool(settings.openai_api_key),
    }


@router.post("/settings/llm")
async def save_llm_config(req: LLMConfigRequest, request: Request):
    """保存 LLM 配置。"""
    try:
        os.environ["LLM_PROVIDER"] = req.provider

        if req.provider in ("openai", "custom"):
            os.environ["OPENAI_API_KEY"] = req.api_key or settings.openai_api_key
            os.environ["OPENAI_BASE_URL"] = req.base_url or "https://api.openai.com/v1"
            os.environ["OPENAI_MODEL"] = req.model or "gpt-4o"
            os.environ["MINIMAX_API_KEY"] = ""
            os.environ["MINIMAX_BASE_URL"] = "https://api.minimax.chat/v1"
            os.environ["MINIMAX_MODEL"] = "MiniMax-M2.7"
        elif req.provider == "minimax":
            os.environ["MINIMAX_API_KEY"] = req.api_key or settings.minimax_api_key
            os.environ["MINIMAX_BASE_URL"] = req.base_url or "https://api.minimax.chat/v1"
            os.environ["MINIMAX_MODEL"] = req.model or "MiniMax-M2.7"
            os.environ["OPENAI_API_KEY"] = ""
            os.environ["OPENAI_BASE_URL"] = "https://api.openai.com/v1"
            os.environ["OPENAI_MODEL"] = "gpt-4o"

        reload_settings()

        import core.llm_service as llm_mod
        llm_mod._llm_service = None

        return {"status": "ok", "message": "LLM 配置已保存"}
    except Exception:
        logger.exception("Failed to save LLM config")
        raise HTTPException(status_code=500, detail="Failed to save LLM config")


@router.post("/settings/llm/test")
async def test_llm_connection(req: LLMConfigRequest):
    """测试 LLM 连接。"""
    try:
        from openai import AsyncOpenAI

        if req.provider == "minimax":
            client = AsyncOpenAI(
                api_key=req.api_key,
                base_url=req.base_url or "https://api.minimax.chat/v1",
            )
        else:
            client = AsyncOpenAI(
                api_key=req.api_key,
                base_url=req.base_url or "https://api.openai.com/v1",
            )

        # 发一个最简单的请求测试
        response = await client.chat.completions.create(
            model=req.model or "gpt-4o",
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=5,
        )
        return {"status": "ok", "message": f"连接成功！模型: {response.model}"}
    except Exception as e:
        return {"status": "error", "message": f"连接失败: {str(e)[:200]}"}
