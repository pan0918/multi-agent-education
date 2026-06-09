"""
WebSocket 实时通信端点。

支持前端与Agent系统的双向实时通信：
- 学生发送消息/答题 → Agent处理 → 实时推送结果

面试要点：
- WebSocket vs HTTP轮询：全双工、低延迟、持久连接
- 断线重连策略：指数退避 + 心跳检测
- 错误处理：JSON解析错误、未知action、异常都要优雅处理
"""

import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

ws_router = APIRouter()
logger = logging.getLogger(__name__)


class ConnectionManager:
    """WebSocket连接管理器。"""

    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}

    async def connect(self, learner_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[learner_id] = websocket
        logger.info("WebSocket connected: %s", learner_id)

    def disconnect(self, learner_id: str):
        self.active_connections.pop(learner_id, None)
        logger.info("WebSocket disconnected: %s", learner_id)

    async def send_to_learner(self, learner_id: str, data: dict):
        ws = self.active_connections.get(learner_id)
        if ws:
            try:
                await ws.send_json(data)
            except Exception:
                logger.exception("Failed to send to learner %s", learner_id)
                self.disconnect(learner_id)


manager = ConnectionManager()


@ws_router.websocket("/ws/{learner_id}")
async def websocket_endpoint(websocket: WebSocket, learner_id: str):
    await manager.connect(learner_id, websocket)
    try:
        while True:
            raw = await websocket.receive_text()

            # JSON解析错误处理
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as e:
                await manager.send_to_learner(learner_id, {
                    "error": f"Invalid JSON: {str(e)}",
                    "event_type": "error",
                    "source": "system",
                    "data": {"message": "消息格式错误，请发送有效的JSON"},
                })
                continue

            action = data.get("action", "")

            # 心跳响应
            if action == "ping":
                await manager.send_to_learner(learner_id, {
                    "event_type": "pong",
                    "source": "system",
                    "data": {},
                    "timestamp": "",
                })
                continue

            orch = websocket.app.state.orchestrator
            if not orch:
                await manager.send_to_learner(learner_id, {
                    "error": "Orchestrator not initialized",
                    "event_type": "error",
                    "source": "system",
                    "data": {"message": "系统初始化中，请稍后再试"},
                })
                continue

            if action == "clear_conversation":
                orch.clear_conversation(learner_id)
                await manager.send_to_learner(learner_id, {
                    "event_type": "conversation.cleared",
                    "source": "system",
                    "data": {},
                    "timestamp": "",
                })
                continue

            if action == "clear_learning_records":
                await orch.clear_learning_records(learner_id)
                await manager.send_to_learner(learner_id, {
                    "event_type": "learning_records.cleared",
                    "source": "system",
                    "data": {},
                    "timestamp": "",
                })
                continue

            try:
                if action == "submit":
                    events = await orch.submit_answer(
                        learner_id,
                        data.get("knowledge_id", ""),
                        data.get("is_correct", False),
                        data.get("time_spent_seconds", 0),
                        data.get("session_id"),
                    )
                elif action == "question":
                    events = await orch.ask_question(
                        learner_id,
                        data.get("knowledge_id", ""),
                        data.get("question", ""),
                        data.get("session_id"),
                    )
                elif action == "message":
                    events = await orch.send_message(
                        learner_id,
                        data.get("message", ""),
                        data.get("knowledge_id", "general"),
                        data.get("session_id"),
                    )
                elif action == "hint":
                    events = await orch.request_hint(
                        learner_id,
                        data.get("knowledge_id", ""),
                        data.get("session_id"),
                    )
                else:
                    await manager.send_to_learner(learner_id, {
                        "error": f"Unknown action: {action}",
                        "event_type": "error",
                        "source": "system",
                        "data": {"message": f"未知操作: {action}，支持 submit/question/message/hint"},
                    })
                    continue

                active_session_id = next(
                    (
                        event.data.get("session_id")
                        for event in events
                        if event.data.get("session_id")
                    ),
                    data.get("session_id"),
                )

                for event in events[-10:]:
                    payload_data = dict(event.data)
                    if active_session_id:
                        payload_data["session_id"] = active_session_id
                    await manager.send_to_learner(
                        learner_id,
                        {
                            "id": event.id,
                            "event_type": event.type.value,
                            "source": event.source,
                            "data": payload_data,
                            "timestamp": event.timestamp.isoformat(),
                        },
                    )
            except Exception:
                logger.exception("Error processing action '%s' for learner %s", action, learner_id)
                await manager.send_to_learner(learner_id, {
                    "error": "Processing failed",
                    "event_type": "error",
                    "source": "system",
                    "data": {"message": "处理请求时出错，请重试"},
                })

    except WebSocketDisconnect:
        manager.disconnect(learner_id)
    except Exception:
        logger.exception("WebSocket error for learner %s", learner_id)
        manager.disconnect(learner_id)
