"""
Agent 编排器 -- 初始化所有Agent并连接到EventBus。

这是系统的"大脑"，负责：
1. 创建EventBus实例
2. 初始化5个Agent并注入EventBus
3. 提供对外接口供API层调用
4. 集成数据库持久化（可选，fallback到内存）
"""

import logging

from core.event_bus import EventBus, Event, EventType
from core.learner_model import LearnerModel
from core.learning_records import LearningRecordStore, get_learning_record_store
from core.llm_service import get_llm_service
from agents import (
    AssessmentAgent,
    TutorAgent,
    CurriculumAgent,
    HintAgent,
    EngagementAgent,
)

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """Agent编排器：管理所有Agent和共享状态。"""

    def __init__(self, record_store: LearningRecordStore | None = None) -> None:
        self.event_bus = EventBus()
        self.learner_models: dict[str, LearnerModel] = {}
        self._db_repo = None  # 延迟初始化
        self.record_store = record_store or get_learning_record_store()

        self.assessment = AssessmentAgent(
            name="AssessmentAgent",
            event_bus=self.event_bus,
            learner_models=self.learner_models,
        )
        self.tutor = TutorAgent(
            name="TutorAgent",
            event_bus=self.event_bus,
            learner_models=self.learner_models,
        )
        self.curriculum = CurriculumAgent(
            name="CurriculumAgent",
            event_bus=self.event_bus,
            learner_models=self.learner_models,
        )
        self.hint = HintAgent(
            name="HintAgent",
            event_bus=self.event_bus,
            learner_models=self.learner_models,
        )
        self.engagement = EngagementAgent(
            name="EngagementAgent",
            event_bus=self.event_bus,
            learner_models=self.learner_models,
        )

        # 注册事件持久化钩子
        self.event_bus.subscribe(EventType.MASTERY_UPDATED, self._persist_mastery_update)
        self.event_bus.subscribe(EventType.ASSESSMENT_COMPLETE, self._persist_event)

        logger.info("AgentOrchestrator initialized with 5 agents")

    async def _get_db_repo(self):
        """延迟初始化数据库仓库。"""
        if self._db_repo is None:
            try:
                from core.database import get_learner_repository
                self._db_repo = await get_learner_repository()
            except Exception:
                logger.exception("Failed to initialize database repository")
        return self._db_repo

    async def _persist_mastery_update(self, event: Event) -> None:
        """持久化mastery更新到数据库。"""
        repo = await self._get_db_repo()
        if not repo or not repo.db.is_available:
            return

        learner_id = event.learner_id
        knowledge_id = event.data.get("knowledge_id", "")
        model = self.learner_models.get(learner_id)
        if not model:
            return

        state = model.knowledge_states.get(knowledge_id)
        if not state:
            return

        await repo.save_learner_state(learner_id, knowledge_id, {
            "mastery": state.mastery,
            "alpha": state.alpha,
            "beta": state.beta,
            "attempts": state.attempts,
            "correct_count": state.correct_count,
            "streak": state.streak,
            "last_attempt": state.last_attempt,
        })

    async def _persist_event(self, event: Event) -> None:
        """持久化事件到数据库。"""
        repo = await self._get_db_repo()
        if not repo or not repo.db.is_available:
            return

        await repo.save_event({
            "event_id": event.id,
            "event_type": event.type.value,
            "source": event.source,
            "learner_id": event.learner_id,
            "data": event.data,
            "correlation_id": event.correlation_id,
        })

    async def submit_answer(
        self,
        learner_id: str,
        knowledge_id: str,
        is_correct: bool,
        time_spent: float = 0,
        session_id: str | None = None,
    ) -> list[Event]:
        """学生提交答案 -> 触发完整的Agent处理链。"""
        session = await self._prepare_session(learner_id, knowledge_id, session_id)
        cursor = self.event_bus.cursor()
        event = Event(
            type=EventType.STUDENT_SUBMISSION,
            source="api",
            learner_id=learner_id,
            data={
                "knowledge_id": knowledge_id,
                "is_correct": is_correct,
                "time_spent_seconds": time_spent,
                "session_id": session["id"],
                "feedback_only": True,
            },
        )
        await self.event_bus.publish(event)
        events = self.event_bus.get_since(cursor, learner_id=learner_id)
        await self._persist_interaction(session["id"], learner_id, knowledge_id, events, "submission")
        return events

    async def ask_question(
        self,
        learner_id: str,
        knowledge_id: str,
        question: str,
        session_id: str | None = None,
    ) -> list[Event]:
        """学生提问 -> 触发Assessment + Tutor处理。"""
        if not self._llm_ready():
            return [self._llm_not_configured_event(learner_id, knowledge_id)]
        session = await self._prepare_session(learner_id, knowledge_id, session_id)
        await self.record_store.add_message(
            session["id"], learner_id, "user", question, knowledge_id
        )
        cursor = self.event_bus.cursor()
        event = Event(
            type=EventType.STUDENT_QUESTION,
            source="api",
            learner_id=learner_id,
            data={"knowledge_id": knowledge_id, "question": question, "session_id": session["id"]},
        )
        await self.event_bus.publish(event)
        events = self.event_bus.get_since(cursor, learner_id=learner_id)
        await self._persist_interaction(session["id"], learner_id, knowledge_id, events, "question")
        return events

    async def send_message(
        self,
        learner_id: str,
        message: str,
        knowledge_id: str = "general",
        session_id: str | None = None,
    ) -> list[Event]:
        """学生发送消息 -> 触发Tutor对话。"""
        if not self._llm_ready():
            return [self._llm_not_configured_event(learner_id, knowledge_id)]
        session = await self._prepare_session(learner_id, knowledge_id, session_id)
        await self.record_store.add_message(
            session["id"], learner_id, "user", message, knowledge_id
        )
        cursor = self.event_bus.cursor()
        event = Event(
            type=EventType.STUDENT_MESSAGE,
            source="api",
            learner_id=learner_id,
            data={"message": message, "knowledge_id": knowledge_id, "session_id": session["id"]},
        )
        await self.event_bus.publish(event)
        events = self.event_bus.get_since(cursor, learner_id=learner_id)
        await self._persist_interaction(session["id"], learner_id, knowledge_id, events, "message")
        return events

    async def request_hint(
        self, learner_id: str, knowledge_id: str, session_id: str | None = None
    ) -> list[Event]:
        """学生主动请求提示 -> 触发Hint Agent。"""
        if not self._llm_ready():
            return [self._llm_not_configured_event(learner_id, knowledge_id)]
        session = await self._prepare_session(learner_id, knowledge_id, session_id)
        cursor = self.event_bus.cursor()
        model = self.learner_models.get(learner_id)
        state = model.get_state(knowledge_id) if model else None
        event = Event(
            type=EventType.HINT_NEEDED,
            source="api",
            learner_id=learner_id,
            data={
                "knowledge_id": knowledge_id,
                "mastery": state.mastery if state else 0.0,
                "attempts": state.attempts if state else 1,
                "level": state.level.value if state else "beginner",
                "session_id": session["id"],
            },
        )
        await self.event_bus.publish(event)
        events = self.event_bus.get_since(cursor, learner_id=learner_id)
        await self._persist_interaction(session["id"], learner_id, knowledge_id, events, "hint")
        return events

    def clear_conversation(self, learner_id: str) -> None:
        """清除该学习者的对话上下文，不清除学习进度。"""
        self.tutor.clear_conversation(learner_id)

    async def clear_learning_records(self, learner_id: str) -> None:
        """清除该学习者的全部学习记录与运行时状态。"""
        await self.record_store.clear_learner(learner_id)
        self.learner_models.pop(learner_id, None)
        self.tutor.clear_conversation(learner_id)
        self.event_bus.clear_history(learner_id=learner_id)

    def get_learner_progress(self, learner_id: str) -> dict:
        """获取学习者进度。"""
        if learner_id not in self.learner_models:
            return {"learner_id": learner_id, "status": "no_data"}
        model = self.learner_models[learner_id]
        return {
            "learner_id": learner_id,
            "progress": model.get_overall_progress(),
            "weak_points": [
                {"id": s.knowledge_id, "mastery": s.mastery}
                for s in model.get_weak_points()
            ],
            "strong_points": [
                {"id": s.knowledge_id, "mastery": s.mastery}
                for s in model.get_strong_points()
            ],
        }

    async def get_learner_progress_async(self, learner_id: str) -> dict:
        await self._restore_learner_model(learner_id)
        return self.get_learner_progress(learner_id)

    async def create_learning_session(self, learner_id: str, knowledge_id: str) -> dict:
        await self._restore_learner_model(learner_id)
        session = await self.record_store.create_session(learner_id, knowledge_id)
        return await self._session_with_detail(learner_id, session["id"])

    async def list_learning_sessions(self, learner_id: str) -> list[dict]:
        return await self.record_store.list_sessions(learner_id)

    async def get_learning_session(self, learner_id: str, session_id: str) -> dict:
        detail = await self._session_with_detail(learner_id, session_id)
        self._restore_tutor_history_from_detail(detail)
        return detail

    async def _prepare_session(
        self, learner_id: str, knowledge_id: str, session_id: str | None
    ) -> dict:
        await self._restore_learner_model(learner_id)
        session = await self.record_store.ensure_session(learner_id, knowledge_id, session_id)
        detail = await self.record_store.get_session(learner_id, session["id"])
        self._restore_tutor_history_from_detail(detail)
        return session

    def _llm_ready(self) -> bool:
        return get_llm_service().is_available

    def _llm_not_configured_event(self, learner_id: str, knowledge_id: str) -> Event:
        return Event(
            type=EventType.LLM_NOT_CONFIGURED,
            source="system",
            learner_id=learner_id,
            data={
                "knowledge_id": knowledge_id,
                "message": "请先配置 LLM API Key、Base URL 和模型名称，配置完成后再开始对话。",
                "action": "open_settings",
            },
        )

    async def _persist_interaction(
        self,
        session_id: str,
        learner_id: str,
        knowledge_id: str,
        events: list[Event],
        reason: str,
    ) -> None:
        for event in events:
            message = self._event_to_message(event)
            if message:
                await self.record_store.add_message(
                    session_id,
                    learner_id,
                    "assistant",
                    message["content"],
                    knowledge_id,
                    timestamp=event.timestamp.isoformat(),
                    agent_source=event.source,
                    metadata=message["metadata"],
                )

        model = self.learner_models.get(learner_id)
        if model:
            await self.record_store.save_learner_model(learner_id, model.to_dict())
            await self.record_store.add_progress_snapshot(
                session_id,
                learner_id,
                self.get_learner_progress(learner_id),
                reason=reason,
            )

    def _event_to_message(self, event: Event) -> dict | None:
        data = event.data
        if event.type == EventType.TEACHING_RESPONSE and data.get("response"):
            return {
                "content": str(data["response"]),
                "metadata": {
                    "event_id": event.id,
                    "event_type": event.type.value,
                    "mastery": data.get("mastery"),
                    "difficulty_level": data.get("difficulty_level"),
                },
            }
        if event.type == EventType.HINT_RESPONSE and data.get("hint_text"):
            return {
                "content": str(data["hint_text"]),
                "metadata": {
                    "event_id": event.id,
                    "event_type": event.type.value,
                    "hint_level": data.get("hint_level"),
                    "hint_level_name": data.get("hint_level_name"),
                },
            }
        if event.type == EventType.ENCOURAGEMENT and data.get("message"):
            return {
                "content": str(data["message"]),
                "metadata": {"event_id": event.id, "event_type": event.type.value},
            }
        return None

    async def _restore_learner_model(self, learner_id: str) -> None:
        if learner_id in self.learner_models:
            return
        model_data = await self.record_store.load_learner_model(learner_id)
        if model_data:
            self.learner_models[learner_id] = LearnerModel.from_dict(model_data)

    async def _session_with_detail(self, learner_id: str, session_id: str) -> dict:
        return await self.record_store.get_session(learner_id, session_id)

    def _restore_tutor_history_from_detail(self, detail: dict) -> None:
        self.tutor.replace_conversation_history(
            detail["learner_id"],
            detail["knowledge_id"],
            [
                {"role": msg["role"], "content": msg["content"]}
                for msg in detail.get("messages", [])
                if msg.get("role") in {"user", "assistant"}
            ],
        )
