"""
单元测试 -- 覆盖核心模块、Agent逻辑和API层。

运行方式：
    cd python/
    python -m pytest tests/ -v
"""

import asyncio
import json
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from core.event_bus import EventBus, Event, EventType
from core.learner_model import LearnerModel, MasteryLevel
from core.spaced_repetition import SpacedRepetition, ReviewItem
from core.knowledge_graph import KnowledgeGraph, KnowledgeNode, build_sample_math_graph


# ─── EventBus Tests ───


@pytest.mark.asyncio
async def test_event_bus_publish_subscribe():
    bus = EventBus()
    received = []

    async def handler(event: Event):
        received.append(event)

    bus.subscribe(EventType.STUDENT_SUBMISSION, handler)

    event = Event(
        type=EventType.STUDENT_SUBMISSION,
        source="test",
        learner_id="student_1",
        data={"knowledge_id": "arithmetic", "is_correct": True},
    )
    await bus.publish(event)

    assert len(received) == 1
    assert received[0].data["is_correct"] is True


@pytest.mark.asyncio
async def test_event_bus_no_handler():
    bus = EventBus()
    event = Event(
        type=EventType.STUDENT_SUBMISSION,
        source="test",
        learner_id="student_1",
    )
    await bus.publish(event)  # Should not raise


@pytest.mark.asyncio
async def test_event_bus_history():
    bus = EventBus()
    for i in range(5):
        await bus.publish(
            Event(
                type=EventType.STUDENT_SUBMISSION,
                source="test",
                learner_id=f"student_{i % 2}",
            )
        )
    assert len(bus.get_history()) == 5
    assert len(bus.get_history(learner_id="student_0")) == 3


@pytest.mark.asyncio
async def test_event_bus_history_max_limit():
    """测试事件历史最大限制。"""
    bus = EventBus()
    bus.MAX_HISTORY_SIZE = 10  # 设置小的限制便于测试
    for i in range(15):
        await bus.publish(
            Event(
                type=EventType.STUDENT_SUBMISSION,
                source="test",
                learner_id="student_1",
            )
        )
    assert len(bus.get_history(limit=100)) == 10


@pytest.mark.asyncio
async def test_event_bus_handler_error_isolation():
    """测试一个handler的异常不影响其他handler。"""
    bus = EventBus()
    results = []

    async def bad_handler(event: Event):
        raise RuntimeError("handler error")

    async def good_handler(event: Event):
        results.append("ok")

    bus.subscribe(EventType.STUDENT_SUBMISSION, bad_handler)
    bus.subscribe(EventType.STUDENT_SUBMISSION, good_handler)

    await bus.publish(
        Event(type=EventType.STUDENT_SUBMISSION, source="test", learner_id="s1")
    )
    assert results == ["ok"]


# ─── LearnerModel / BKT Tests ───


def test_bkt_correct_answer_increases_mastery():
    model = LearnerModel("student_1")
    state = model.get_state("arithmetic")
    initial = state.mastery

    state = model.update_mastery("arithmetic", is_correct=True)
    assert state.mastery > initial


def test_bkt_wrong_answer_updates_mastery():
    model = LearnerModel("student_1")
    model.update_mastery("arithmetic", is_correct=True)
    model.update_mastery("arithmetic", is_correct=True)
    state_after_correct = model.get_state("arithmetic").mastery

    model.update_mastery("arithmetic", is_correct=False)
    state_after_wrong = model.get_state("arithmetic").mastery
    assert state_after_wrong < state_after_correct


def test_mastery_level_progression():
    model = LearnerModel("student_1")
    state = model.get_state("arithmetic")
    assert state.level == MasteryLevel.NOT_STARTED

    for _ in range(20):
        model.update_mastery("arithmetic", is_correct=True)

    state = model.get_state("arithmetic")
    assert state.level == MasteryLevel.MASTERED


def test_weak_points():
    model = LearnerModel("student_1")
    model.update_mastery("algebra", is_correct=False)
    model.update_mastery("algebra", is_correct=False)
    model.update_mastery("geometry", is_correct=True)
    model.update_mastery("geometry", is_correct=True)

    weak = model.get_weak_points(threshold=0.5)
    assert any(s.knowledge_id == "algebra" for s in weak)


def test_overall_progress():
    model = LearnerModel("student_1")
    model.update_mastery("a", is_correct=True)
    model.update_mastery("b", is_correct=False)

    progress = model.get_overall_progress()
    assert progress["total_knowledge_points"] == 2
    assert progress["total_attempts"] == 2


def test_bkt_streak_tracking():
    """测试连续正确次数追踪。"""
    model = LearnerModel("student_1")
    model.update_mastery("a", is_correct=True)
    model.update_mastery("a", is_correct=True)
    model.update_mastery("a", is_correct=True)
    assert model.get_state("a").streak == 3

    model.update_mastery("a", is_correct=False)
    assert model.get_state("a").streak == 0


def test_bkt_confidence():
    """测试置信度随尝试次数增加。"""
    model = LearnerModel("student_1")
    state = model.get_state("a")
    initial_confidence = state.confidence

    for _ in range(10):
        model.update_mastery("a", is_correct=True)

    assert model.get_state("a").confidence > initial_confidence


def test_to_dict():
    """测试序列化。"""
    model = LearnerModel("student_1")
    model.update_mastery("a", is_correct=True)
    d = model.to_dict()
    assert d["learner_id"] == "student_1"
    assert "a" in d["knowledge_states"]
    assert d["total_interactions"] == 1


def test_learner_model_restores_from_persisted_state():
    """服务重启后，BKT 状态应能从持久化数据恢复并继续更新。"""
    model = LearnerModel("student_1")
    model.update_mastery("probability", is_correct=True)
    saved = model.to_dict()

    restored = LearnerModel.from_dict(saved)
    before = restored.get_state("probability").mastery
    restored.update_mastery("probability", is_correct=True)

    assert restored.learner_id == "student_1"
    assert restored.total_interactions == 2
    assert restored.get_state("probability").mastery > before


# ─── SpacedRepetition / SM-2 Tests ───


def test_sm2_correct_increases_interval():
    sr = SpacedRepetition()
    item = ReviewItem(knowledge_id="test")

    item = sr.review(item, quality=5)
    assert item.interval_days == 1
    assert item.repetition == 1

    item = sr.review(item, quality=5)
    assert item.interval_days == 6
    assert item.repetition == 2

    item = sr.review(item, quality=5)
    assert item.interval_days > 6


def test_sm2_bad_quality_resets():
    sr = SpacedRepetition()
    item = ReviewItem(knowledge_id="test")

    item = sr.review(item, quality=5)
    item = sr.review(item, quality=5)
    item = sr.review(item, quality=5)

    item = sr.review(item, quality=1)
    assert item.repetition == 0
    assert item.interval_days == 1


def test_sm2_ef_adjustment():
    sr = SpacedRepetition()
    item = ReviewItem(knowledge_id="test")
    initial_ef = item.easiness_factor

    item = sr.review(item, quality=5)
    assert item.easiness_factor >= initial_ef

    item2 = ReviewItem(knowledge_id="test2")
    item2 = sr.review(item2, quality=2)
    assert item2.easiness_factor < initial_ef


def test_sm2_due_items():
    sr = SpacedRepetition()
    item1 = ReviewItem(knowledge_id="a")
    item2 = ReviewItem(knowledge_id="b")

    due = sr.get_due_items([item1, item2])
    assert len(due) == 2  # Both are due (next_review = now)


def test_sm2_study_schedule():
    """测试学习计划生成。"""
    sr = SpacedRepetition()
    items = [ReviewItem(knowledge_id=f"kp_{i}") for i in range(5)]
    schedule = sr.get_study_schedule(items, days_ahead=7)
    assert isinstance(schedule, dict)


# ─── KnowledgeGraph Tests ───


def test_graph_topological_sort():
    graph = KnowledgeGraph()
    graph.add_node(KnowledgeNode(id="a", name="A"))
    graph.add_node(KnowledgeNode(id="b", name="B", prerequisites=["a"]))
    graph.add_node(KnowledgeNode(id="c", name="C", prerequisites=["a", "b"]))

    order = graph.topological_sort()
    assert order.index("a") < order.index("b")
    assert order.index("b") < order.index("c")


def test_graph_ready_nodes():
    graph = KnowledgeGraph()
    graph.add_node(KnowledgeNode(id="a", name="A"))
    graph.add_node(KnowledgeNode(id="b", name="B", prerequisites=["a"]))
    graph.add_node(KnowledgeNode(id="c", name="C", prerequisites=["a"]))

    ready = graph.get_ready_nodes(mastered_ids=set())
    assert ready == ["a"]

    ready = graph.get_ready_nodes(mastered_ids={"a"})
    assert set(ready) == {"b", "c"}


def test_graph_learning_path():
    graph = KnowledgeGraph()
    graph.add_node(KnowledgeNode(id="a", name="A"))
    graph.add_node(KnowledgeNode(id="b", name="B", prerequisites=["a"]))
    graph.add_node(KnowledgeNode(id="c", name="C", prerequisites=["b"]))

    path = graph.get_learning_path("c", mastered_ids=set())
    assert path == ["a", "b", "c"]

    path = graph.get_learning_path("c", mastered_ids={"a"})
    assert path == ["b", "c"]


def test_sample_math_graph():
    graph = build_sample_math_graph()
    assert len(graph.nodes) == 20
    order = graph.topological_sort()
    assert order[0] == "arithmetic"


def test_graph_prerequisites():
    """测试前置知识查询。"""
    graph = build_sample_math_graph()
    prereqs = graph.get_all_prerequisites("quadratic_eq")
    assert "linear_eq_1" in prereqs
    assert "algebraic_expr" in prereqs


def test_graph_learning_path_to_target():
    """测试到目标知识点的学习路径。"""
    graph = build_sample_math_graph()
    path = graph.get_learning_path("quadratic_func", mastered_ids={"arithmetic", "fractions"})
    assert isinstance(path, list)
    assert "quadratic_func" in path


# ─── Agent Tests ───


@pytest.mark.asyncio
async def test_assessment_agent_handles_submission():
    """测试Assessment Agent处理答题提交。"""
    from agents.assessment_agent import AssessmentAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.MASTERY_UPDATED, capture)
    bus.subscribe(EventType.ASSESSMENT_COMPLETE, capture)
    bus.subscribe(EventType.WEAKNESS_DETECTED, capture)

    agent = AssessmentAgent(
        name="AssessmentAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    event = Event(
        type=EventType.STUDENT_SUBMISSION,
        source="test",
        learner_id="student_1",
        data={"knowledge_id": "arithmetic", "is_correct": True},
    )
    await bus.publish(event)

    event_types = [e.type for e in received_events]
    assert EventType.MASTERY_UPDATED in event_types
    assert EventType.ASSESSMENT_COMPLETE in event_types


@pytest.mark.asyncio
async def test_tutor_agent_handles_assessment():
    """测试Tutor Agent处理评估结果。"""
    from agents.tutor_agent import TutorAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.TEACHING_RESPONSE, capture)

    # 先创建一个learner model
    model = LearnerModel("student_1")
    model.update_mastery("arithmetic", is_correct=True)
    learner_models["student_1"] = model

    agent = TutorAgent(
        name="TutorAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    event = Event(
        type=EventType.ASSESSMENT_COMPLETE,
        source="AssessmentAgent",
        learner_id="student_1",
        data={
            "knowledge_id": "arithmetic",
            "is_correct": True,
            "mastery": 0.5,
            "level": "developing",
        },
    )
    await bus.publish(event)

    assert len(received_events) >= 1
    assert received_events[0].type == EventType.TEACHING_RESPONSE


@pytest.mark.asyncio
async def test_tutor_agent_requests_hint_on_failure():
    """测试Tutor Agent在连续失败后请求提示。"""
    from agents.tutor_agent import TutorAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.HINT_NEEDED, capture)

    model = LearnerModel("student_1")
    learner_models["student_1"] = model

    agent = TutorAgent(
        name="TutorAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    # 第一次失败
    event1 = Event(
        type=EventType.ASSESSMENT_COMPLETE,
        source="AssessmentAgent",
        learner_id="student_1",
        data={"knowledge_id": "arithmetic", "is_correct": False, "mastery": 0.1, "level": "beginner"},
    )
    await bus.publish(event1)
    assert len(received_events) == 0  # 第一次失败不请求提示

    # 第二次失败
    await bus.publish(event1)
    assert len(received_events) >= 1  # 第二次失败后请求提示
    assert received_events[0].type == EventType.HINT_NEEDED


@pytest.mark.asyncio
async def test_tutor_agent_does_not_duplicate_hint_response():
    """HintAgent 的回复由前端直接展示，Tutor 不应再转发一遍。"""
    from agents.tutor_agent import TutorAgent

    bus = EventBus()
    learner_models = {"student_1": LearnerModel("student_1")}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.TEACHING_RESPONSE, capture)

    TutorAgent(
        name="TutorAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    await bus.publish(
        Event(
            type=EventType.HINT_RESPONSE,
            source="HintAgent",
            learner_id="student_1",
            data={"knowledge_id": "statistics", "hint_text": "先找平均数。"},
        )
    )

    assert received_events == []


@pytest.mark.asyncio
async def test_tutor_agent_passes_recent_conversation_to_llm():
    """连续对话时，第二轮 LLM 调用应包含上一轮用户和助手上下文。"""
    from agents.tutor_agent import TutorAgent

    bus = EventBus()
    learner_models = {"student_1": LearnerModel("student_1")}

    agent = TutorAgent(
        name="TutorAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(side_effect=["第一轮回复", "第二轮回复"])

    with patch("agents.tutor_agent.get_llm_service", return_value=fake_llm):
        await bus.publish(
            Event(
                type=EventType.STUDENT_MESSAGE,
                source="api",
                learner_id="student_1",
                data={"knowledge_id": "statistics", "message": "什么是统计？"},
            )
        )
        await bus.publish(
            Event(
                type=EventType.STUDENT_MESSAGE,
                source="api",
                learner_id="student_1",
                data={"knowledge_id": "statistics", "message": "100次吧"},
            )
        )

    second_messages = fake_llm.chat.await_args_list[1].args[0]
    assert {"role": "user", "content": "什么是统计？"} in second_messages
    assert {"role": "assistant", "content": "第一轮回复"} in second_messages


@pytest.mark.asyncio
async def test_tutor_agent_reports_config_error_when_configured_llm_fails():
    """已配置但调用失败时，不应降级成看似真实的模板教学回复。"""
    from agents.tutor_agent import TutorAgent

    bus = EventBus()
    learner_models = {"student_1": LearnerModel("student_1")}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.TEACHING_RESPONSE, capture)
    TutorAgent(
        name="TutorAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value=None)

    with patch("agents.tutor_agent.get_llm_service", return_value=fake_llm):
        await bus.publish(
            Event(
                type=EventType.STUDENT_MESSAGE,
                source="api",
                learner_id="student_1",
                data={"knowledge_id": "probability", "message": "什么是大数定律？"},
            )
        )

    assert received_events
    response = received_events[0].data["response"]
    assert "模型调用失败" in response
    assert "什么是大数定律" not in response


@pytest.mark.asyncio
async def test_hint_agent_provides_hint():
    """测试Hint Agent提供提示。"""
    from agents.hint_agent import HintAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.HINT_RESPONSE, capture)

    agent = HintAgent(
        name="HintAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    event = Event(
        type=EventType.HINT_NEEDED,
        source="TutorAgent",
        learner_id="student_1",
        data={"knowledge_id": "arithmetic", "mastery": 0.1, "attempts": 2, "level": "beginner"},
    )
    await bus.publish(event)

    assert len(received_events) >= 1
    assert received_events[0].type == EventType.HINT_RESPONSE
    assert "hint_text" in received_events[0].data
    assert "hint_level" in received_events[0].data


@pytest.mark.asyncio
async def test_hint_agent_reports_config_error_when_configured_llm_fails():
    """已配置但提示生成失败时，不应返回随机模板提示。"""
    from agents.hint_agent import HintAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.HINT_RESPONSE, capture)
    HintAgent(
        name="HintAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value=None)

    with patch("agents.hint_agent.get_llm_service", return_value=fake_llm):
        await bus.publish(
            Event(
                type=EventType.HINT_NEEDED,
                source="api",
                learner_id="student_1",
                data={"knowledge_id": "probability", "mastery": 0.2, "attempts": 1},
            )
        )

    assert received_events
    assert "模型调用失败" in received_events[0].data["hint_text"]


@pytest.mark.asyncio
async def test_hint_agent_escalates_hint_level():
    """测试Hint Agent随尝试次数升级提示级别。"""
    from agents.hint_agent import HintAgent, HintLevel

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.HINT_RESPONSE, capture)

    agent = HintAgent(
        name="HintAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    # 第一次提示应该是Level 1
    level1 = agent._determine_hint_level("s1", "arithmetic", 0.1, 1)
    assert level1 == HintLevel.METACOGNITIVE

    # 多次提示后应该升级
    agent._hint_history["s1:arithmetic"] = 4
    level3 = agent._determine_hint_level("s1", "arithmetic", 0.1, 5)
    assert level3 == HintLevel.TARGETED


@pytest.mark.asyncio
async def test_engagement_agent_detects_frustration():
    """测试Engagement Agent检测挫败状态。"""
    from agents.engagement_agent import EngagementAgent, LearnerEngagement, LearningState

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.ENGAGEMENT_ALERT, capture)
    bus.subscribe(EventType.PACE_ADJUSTMENT, capture)

    agent = EngagementAgent(
        name="EngagementAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    # 模拟连续错误
    eng = agent._get_engagement("student_1")
    eng.consecutive_errors = 3
    eng.recent_results = [False, False, False]

    state = agent._detect_state(eng)
    assert state == LearningState.FRUSTRATED


@pytest.mark.asyncio
async def test_engagement_agent_detects_boredom():
    """测试Engagement Agent检测无聊状态。"""
    from agents.engagement_agent import EngagementAgent, LearnerEngagement, LearningState

    bus = EventBus()
    learner_models = {}

    agent = EngagementAgent(
        name="EngagementAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    eng = agent._get_engagement("student_1")
    eng.consecutive_correct = 5
    eng.recent_results = [True] * 10

    state = agent._detect_state(eng)
    assert state == LearningState.BORED


@pytest.mark.asyncio
async def test_curriculum_agent_recommends_next():
    """测试Curriculum Agent推荐下一个知识点。"""
    from agents.curriculum_agent import CurriculumAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.NEXT_TOPIC, capture)

    model = LearnerModel("student_1")
    # 掌握算术
    for _ in range(20):
        model.update_mastery("arithmetic", is_correct=True)
    learner_models["student_1"] = model

    agent = CurriculumAgent(
        name="CurriculumAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    event = Event(
        type=EventType.MASTERY_UPDATED,
        source="AssessmentAgent",
        learner_id="student_1",
        data={"knowledge_id": "arithmetic", "mastery": 0.95, "level": "mastered"},
    )
    await bus.publish(event)

    # 应该推荐下一个可学知识点
    topic_events = [e for e in received_events if e.type == EventType.NEXT_TOPIC]
    assert len(topic_events) >= 1


@pytest.mark.asyncio
async def test_curriculum_agent_pace_adjustment():
    """测试Curriculum Agent处理节奏调整。"""
    from agents.curriculum_agent import CurriculumAgent

    bus = EventBus()
    learner_models = {}
    received_events = []

    async def capture(event: Event):
        received_events.append(event)

    bus.subscribe(EventType.PATH_UPDATED, capture)

    model = LearnerModel("student_1")
    learner_models["student_1"] = model

    agent = CurriculumAgent(
        name="CurriculumAgent",
        event_bus=bus,
        learner_models=learner_models,
    )

    event = Event(
        type=EventType.PACE_ADJUSTMENT,
        source="EngagementAgent",
        learner_id="student_1",
        data={"action": "slow_down", "reason": "frustration_detected"},
    )
    await bus.publish(event)

    path_events = [e for e in received_events if e.type == EventType.PATH_UPDATED]
    assert len(path_events) >= 1
    assert path_events[0].data["reason"] == "pace_slow_down"


# ─── Integration Tests ───


@pytest.mark.asyncio
async def test_full_event_flow():
    """端到端测试：学生答题反馈 -> Assessment 更新进度。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    events = await orch.submit_answer("student_1", "arithmetic", True, 30.0)

    event_types = [e.type for e in events]
    assert EventType.STUDENT_SUBMISSION in event_types
    assert EventType.MASTERY_UPDATED in event_types
    assert EventType.ASSESSMENT_COMPLETE in event_types
    assert EventType.TEACHING_RESPONSE not in event_types


@pytest.mark.asyncio
async def test_full_flow_wrong_answer_triggers_hint():
    """快捷反馈连续答错只记录薄弱状态，不应向聊天区插入提示消息。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()

    # 第一次答错
    await orch.submit_answer("student_1", "arithmetic", False, 30.0)
    # 第二次答错
    events = await orch.submit_answer("student_1", "arithmetic", False, 30.0)

    event_types = [e.type for e in events]
    assert EventType.MASTERY_UPDATED in event_types
    assert EventType.HINT_NEEDED not in event_types
    assert EventType.HINT_RESPONSE not in event_types


@pytest.mark.asyncio
async def test_orchestrator_progress():
    """测试获取学习进度。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    await orch.submit_answer("student_1", "arithmetic", True, 30.0)

    progress = orch.get_learner_progress("student_1")
    assert progress["learner_id"] == "student_1"
    assert "progress" in progress
    assert progress["progress"]["total_knowledge_points"] == 1


@pytest.mark.asyncio
async def test_submit_answer_feedback_does_not_generate_chat_messages():
    """点击答对/答错是后台记录行为，不应生成新的 AI 聊天气泡或调用 LLM。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value="不应该出现在聊天里")

    with (
        patch("agents.tutor_agent.get_llm_service", return_value=fake_llm),
        patch("agents.hint_agent.get_llm_service", return_value=fake_llm),
    ):
        correct_events = await orch.submit_answer("student_1", "statistics", True, 10.0)
        wrong_events = await orch.submit_answer("student_1", "statistics", False, 10.0)

    event_types = [event.type for event in [*correct_events, *wrong_events]]
    assert EventType.MASTERY_UPDATED in event_types
    assert EventType.ASSESSMENT_COMPLETE in event_types
    assert EventType.TEACHING_RESPONSE not in event_types
    assert EventType.HINT_NEEDED not in event_types
    assert EventType.HINT_RESPONSE not in event_types
    assert EventType.ENCOURAGEMENT not in event_types
    fake_llm.chat.assert_not_awaited()


@pytest.mark.asyncio
async def test_orchestrator_no_data():
    """测试无数据时获取进度。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    progress = orch.get_learner_progress("nonexistent")
    assert progress["status"] == "no_data"


@pytest.mark.asyncio
async def test_orchestrator_send_message():
    """测试发送消息。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value="这是一个测试回复。")

    with (
        patch("api.orchestrator.get_llm_service", return_value=fake_llm),
        patch("agents.tutor_agent.get_llm_service", return_value=fake_llm),
    ):
        events = await orch.send_message("student_1", "什么是二次方程？", "quadratic_eq")

    event_types = [e.type for e in events]
    assert EventType.STUDENT_MESSAGE in event_types
    assert EventType.TEACHING_RESPONSE in event_types


@pytest.mark.asyncio
async def test_orchestrator_requires_llm_before_interaction():
    """未配置 LLM 时，不应进入模板教学回复或写入学习记录。"""
    import core.llm_service as llm_mod
    from api.orchestrator import AgentOrchestrator
    from config.settings import settings

    original = settings.model_dump()
    original_singleton = llm_mod._llm_service
    settings.openai_api_key = ""
    settings.minimax_api_key = ""
    llm_mod._llm_service = None

    try:
        orch = AgentOrchestrator()
        events = await orch.send_message("student_1", "什么是大数定律？", "probability")

        assert [event.type.value for event in events] == ["llm.not_configured"]
        assert events[0].source == "system"
        assert "先配置 LLM" in events[0].data["message"]
        assert await orch.list_learning_sessions("student_1") == []
        assert orch.get_learner_progress("student_1")["status"] == "no_data"
    finally:
        for key, value in original.items():
            setattr(settings, key, value)
        llm_mod._llm_service = original_singleton


@pytest.mark.asyncio
async def test_orchestrator_returns_only_new_events_per_message():
    """连续对话时，第二次调用不应回放第一次的Agent回复。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    first_events = await orch.send_message("student_1", "什么是二次方程？", "quadratic_eq")
    second_events = await orch.send_message("student_1", "能换个例子吗？", "quadratic_eq")

    first_ids = {event.id for event in first_events}
    second_ids = {event.id for event in second_events}

    assert first_ids
    assert second_ids
    assert first_ids.isdisjoint(second_ids)


@pytest.mark.asyncio
async def test_orchestrator_persists_conversation_messages_and_progress(tmp_path):
    """一次学习会话应持久化用户消息、Agent 回复和学习进度快照。"""
    from api.orchestrator import AgentOrchestrator
    from core.learning_records import LearningRecordStore

    store = LearningRecordStore(tmp_path / "records.json")
    orch = AgentOrchestrator(record_store=store)
    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value="概率是描述随机事件可能性的工具。")

    session = await orch.create_learning_session("student_1", "probability")
    with (
        patch("api.orchestrator.get_llm_service", return_value=fake_llm),
        patch("agents.tutor_agent.get_llm_service", return_value=fake_llm),
    ):
        await orch.send_message("student_1", "概率初步怎么理解？", "probability", session["id"])
    await orch.submit_answer("student_1", "probability", True, 20.0, session["id"])

    detail = await orch.get_learning_session("student_1", session["id"])
    messages = detail["messages"]

    assert detail["knowledge_id"] == "probability"
    assert [m["role"] for m in messages].count("user") == 1
    assert any(m["role"] == "assistant" for m in messages)
    assert detail["progress_snapshots"]
    assert detail["progress_snapshots"][-1]["progress"]["progress"]["total_attempts"] == 1


@pytest.mark.asyncio
async def test_orchestrator_loads_persisted_progress_after_restart(tmp_path):
    """同一个持久化文件创建的新编排器，应恢复历史学习进度。"""
    from api.orchestrator import AgentOrchestrator
    from core.learning_records import LearningRecordStore

    store = LearningRecordStore(tmp_path / "records.json")
    first = AgentOrchestrator(record_store=store)
    session = await first.create_learning_session("student_1", "probability")
    await first.submit_answer("student_1", "probability", True, 20.0, session["id"])

    second = AgentOrchestrator(record_store=LearningRecordStore(tmp_path / "records.json"))
    progress = await second.get_learner_progress_async("student_1")

    assert progress["progress"]["total_attempts"] == 1
    assert progress["progress"]["total_correct"] == 1


@pytest.mark.asyncio
async def test_learning_sessions_are_listed_by_recent_activity(tmp_path):
    """学习工作台应能按最近更新时间展示所有历史对话。"""
    from api.orchestrator import AgentOrchestrator
    from core.learning_records import LearningRecordStore

    orch = AgentOrchestrator(record_store=LearningRecordStore(tmp_path / "records.json"))
    older = await orch.create_learning_session("student_1", "probability")
    newer = await orch.create_learning_session("student_1", "statistics")
    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value="统计用于整理和分析数据。")

    with (
        patch("api.orchestrator.get_llm_service", return_value=fake_llm),
        patch("agents.tutor_agent.get_llm_service", return_value=fake_llm),
    ):
        await orch.send_message("student_1", "统计是什么？", "statistics", newer["id"])

    sessions = await orch.list_learning_sessions("student_1")

    assert [s["id"] for s in sessions] == [newer["id"], older["id"]]
    assert sessions[0]["message_count"] >= 2


@pytest.mark.asyncio
async def test_orchestrator_request_hint():
    """测试学生主动请求提示。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    fake_llm = MagicMock()
    fake_llm.is_available = True
    fake_llm.chat = AsyncMock(return_value="先看题目中的已知条件，再找对应公式。")

    with (
        patch("api.orchestrator.get_llm_service", return_value=fake_llm),
        patch("agents.hint_agent.get_llm_service", return_value=fake_llm),
    ):
        events = await orch.request_hint("student_1", "quadratic_eq")

    event_types = [e.type for e in events]
    assert EventType.HINT_NEEDED in event_types
    assert EventType.HINT_RESPONSE in event_types


def test_orchestrator_clear_conversation_keeps_progress():
    """清空对话上下文不应清空学习进度。"""
    from api.orchestrator import AgentOrchestrator

    orch = AgentOrchestrator()
    model = orch.tutor.get_learner_model("student_1")
    model.update_mastery("statistics", is_correct=True)
    orch.tutor._append_history("student_1", "statistics", "user", "什么是统计？")

    orch.clear_conversation("student_1")

    assert orch.tutor._get_recent_history("student_1", "statistics") == []
    assert orch.get_learner_progress("student_1")["progress"]["total_attempts"] == 1


@pytest.mark.asyncio
async def test_orchestrator_clear_learning_records_resets_runtime_and_store(tmp_path):
    """清空学习记录应重置会话、消息、事件历史与内存进度。"""
    from api.orchestrator import AgentOrchestrator
    from core.learning_records import LearningRecordStore

    orch = AgentOrchestrator(record_store=LearningRecordStore(tmp_path / "records.json"))
    session = await orch.create_learning_session("student_1", "statistics")
    await orch.submit_answer("student_1", "statistics", True, 20.0, session["id"])
    orch.tutor._append_history("student_1", "statistics", "user", "统计是什么？")

    await orch.clear_learning_records("student_1")

    assert await orch.list_learning_sessions("student_1") == []
    assert orch.get_learner_progress("student_1")["status"] == "no_data"
    assert orch.event_bus.get_history(learner_id="student_1") == []
    assert orch.tutor._get_recent_history("student_1", "statistics") == []


def test_reload_settings_updates_runtime_values():
    from config.settings import reload_settings, settings

    original = settings.model_dump()
    old_env = {
        "LLM_PROVIDER": os.environ.get("LLM_PROVIDER"),
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY"),
        "OPENAI_BASE_URL": os.environ.get("OPENAI_BASE_URL"),
        "OPENAI_MODEL": os.environ.get("OPENAI_MODEL"),
    }

    try:
        os.environ["LLM_PROVIDER"] = "custom"
        os.environ["OPENAI_API_KEY"] = "runtime-key"
        os.environ["OPENAI_BASE_URL"] = "https://runtime.example/v1"
        os.environ["OPENAI_MODEL"] = "gpt-runtime"

        reload_settings()

        assert settings.llm_provider == "custom"
        assert settings.openai_api_key == "runtime-key"
        assert settings.openai_base_url == "https://runtime.example/v1"
        assert settings.openai_model == "gpt-runtime"
    finally:
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        for key, value in original.items():
            setattr(settings, key, value)


def test_llm_service_uses_configured_openai_base_url():
    from config.settings import settings
    from core.llm_service import LLMService

    original = settings.model_dump()
    settings.openai_api_key = "test-key"
    settings.openai_base_url = "https://custom.example/v1"
    settings.minimax_api_key = ""

    try:
        with patch("openai.AsyncOpenAI", return_value=MagicMock()) as client_cls:
            LLMService()

        client_cls.assert_called_once_with(
            api_key="test-key",
            base_url="https://custom.example/v1",
        )
    finally:
        for key, value in original.items():
            setattr(settings, key, value)


@pytest.mark.asyncio
async def test_llm_service_prefers_configured_provider():
    from config.settings import settings
    from core.llm_service import LLMService

    original_provider = getattr(settings, "llm_provider", "openai")
    settings.llm_provider = "minimax"

    try:
        service = LLMService.__new__(LLMService)
        service._openai_client = object()
        service._minimax_client = object()
        service._call_openai = AsyncMock(return_value="openai-result")
        service._call_minimax = AsyncMock(return_value="minimax-result")

        result = await service.chat([{"role": "user", "content": "hi"}])

        assert result == "minimax-result"
        service._call_minimax.assert_awaited_once()
        service._call_openai.assert_not_called()
    finally:
        settings.llm_provider = original_provider


@pytest.mark.asyncio
async def test_save_llm_config_refreshes_runtime_and_resets_singleton():
    from api.routes import LLMConfigRequest, save_llm_config
    from config.settings import settings
    import core.llm_service as llm_mod

    original = settings.model_dump()
    old_env = {
        "LLM_PROVIDER": os.environ.get("LLM_PROVIDER"),
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY"),
        "OPENAI_BASE_URL": os.environ.get("OPENAI_BASE_URL"),
        "OPENAI_MODEL": os.environ.get("OPENAI_MODEL"),
        "MINIMAX_API_KEY": os.environ.get("MINIMAX_API_KEY"),
        "MINIMAX_BASE_URL": os.environ.get("MINIMAX_BASE_URL"),
        "MINIMAX_MODEL": os.environ.get("MINIMAX_MODEL"),
    }
    original_singleton = llm_mod._llm_service
    llm_mod._llm_service = object()

    try:
        result = await save_llm_config(
            LLMConfigRequest(
                provider="custom",
                api_key="saved-key",
                base_url="https://saved.example/v1",
                model="gpt-saved",
            ),
            MagicMock(),
        )

        assert result["status"] == "ok"
        assert settings.llm_provider == "custom"
        assert settings.openai_api_key == "saved-key"
        assert settings.openai_base_url == "https://saved.example/v1"
        assert settings.openai_model == "gpt-saved"
        assert llm_mod._llm_service is None
    finally:
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        for key, value in original.items():
            setattr(settings, key, value)
        llm_mod._llm_service = original_singleton


@pytest.mark.asyncio
async def test_get_llm_config_returns_active_runtime_settings():
    from api.routes import get_llm_config
    from config.settings import settings

    original = settings.model_dump()
    settings.llm_provider = "custom"
    settings.openai_base_url = "https://active.example/v1"
    settings.openai_model = "gpt-active"
    settings.openai_api_key = "secret"

    try:
        result = await get_llm_config()

        assert result["provider"] == "custom"
        assert result["base_url"] == "https://active.example/v1"
        assert result["model"] == "gpt-active"
        assert result["has_api_key"] is True
    finally:
        for key, value in original.items():
            setattr(settings, key, value)
