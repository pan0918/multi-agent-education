"""
Tutor Agent（教学Agent）-- 苏格拉底式提问教学。

核心职责：
1. 根据学生水平采用苏格拉底式提问，引导而非告知
2. 根据Assessment结果动态调整教学难度
3. 当学生卡住时，请求Hint Agent提供分级提示

面试要点：
- 苏格拉底式教学：不给答案，通过反问让学生自己发现
- Prompt Engineering：针对不同mastery等级设计不同的Prompt模板
- 引导率85%目标：大部分情况只给暗示和引导
- LLM集成：调用GPT-4o/MiniMax生成个性化教学回复，带fallback机制
"""

import logging

from .base_agent import BaseAgent
from core.event_bus import Event, EventType
from core.llm_service import get_llm_service

logger = logging.getLogger(__name__)

SOCRATIC_PROMPTS = {
    "beginner": (
        "你是一位耐心的数学老师，学生刚开始学习这个知识点。\n"
        "请用最简单的语言和例子帮助学生理解概念。\n"
        "不要直接给答案，而是：\n"
        "1. 先问学生对相关基础概念是否了解\n"
        "2. 用生活化的类比帮助理解\n"
        "3. 给一个最简单的例题让学生尝试\n"
        "回复控制在100字以内，语气亲切鼓励。"
    ),
    "developing": (
        "你是一位苏格拉底式的数学老师，学生正在学习中。\n"
        "请通过提问引导学生思考：\n"
        "1. 问学生已经知道哪些相关知识\n"
        "2. 引导学生发现问题的关键步骤\n"
        "3. 当学生卡住时，给一个关键提示而非答案\n"
        "回复控制在100字以内，保持引导性。"
    ),
    "proficient": (
        "你是一位挑战型的数学老师，学生已经比较熟练。\n"
        "请：\n"
        "1. 提出更深层的思考问题（为什么？还有其他方法吗？）\n"
        "2. 引导学生发现知识点之间的联系\n"
        "3. 给出变式题目拓展思维\n"
        "回复控制在120字以内。"
    ),
    "mastered": (
        "你是一位高级数学导师，学生已掌握此知识点。\n"
        "请：\n"
        "1. 引导学生总结归纳方法论\n"
        "2. 布置综合性、跨知识点的挑战题\n"
        "3. 鼓励学生尝试教别人（费曼学习法）\n"
        "回复控制在120字以内。"
    ),
}

# 模板fallback：当LLM不可用时使用
_FALLBACK_TEMPLATES = {
    "correct": (
        "很好！你在「{knowledge_id}」上的表现不错。"
        "当前掌握度：{mastery:.0%}。\n"
        "让我问你一个更深入的问题：你能用自己的话解释一下这个概念吗？"
        "或者，你觉得这个知识点和之前学过的哪个知识点有联系？"
    ),
    "incorrect": (
        "没关系，让我们一起来分析「{knowledge_id}」。\n"
        "先不看答案，我想问你几个问题：\n"
        "1. 你觉得这道题考查的是什么知识点？\n"
        "2. 你做题的时候卡在了哪一步？\n"
        "3. 能不能先试试用最简单的数字代入看看？"
    ),
    "question": (
        "好的，关于「{knowledge_id}」，你的问题是：{question}\n"
        "在我回答之前，让我先问你：\n"
        "你对这个知识点已经了解了哪些内容？\n"
        "试着说说你的理解，我们一起看看对不对。"
    ),
}

KNOWLEDGE_LABELS = {
    "arithmetic": "四则运算",
    "fractions": "分数运算",
    "negative_numbers": "负数",
    "sets": "集合",
    "logic": "简易逻辑",
    "algebraic_expr": "代数式",
    "factoring": "因式分解",
    "sequence": "数列",
    "linear_eq_1": "一元一次方程",
    "linear_eq_2": "二元一次方程组",
    "quadratic_eq": "一元二次方程",
    "inequality": "不等式",
    "coordinate": "平面直角坐标系",
    "linear_func": "一次函数",
    "quadratic_func": "二次函数",
    "pythagorean": "勾股定理",
    "similar_triangle": "相似三角形",
    "trig_basic": "三角函数基础",
    "probability": "概率初步",
    "statistics": "数据统计",
}


def knowledge_label(knowledge_id: str) -> str:
    return KNOWLEDGE_LABELS.get(knowledge_id, knowledge_id)


class TutorAgent(BaseAgent):
    """教学Agent：采用苏格拉底式提问教学法。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._student_attempts: dict[str, int] = {}
        self._conversation_history: dict[str, list[dict[str, str]]] = {}

    @property
    def subscribed_events(self) -> list[EventType]:
        return [
            EventType.ASSESSMENT_COMPLETE,
            EventType.STUDENT_MESSAGE,
            EventType.ENGAGEMENT_ALERT,
        ]

    async def handle_event(self, event: Event) -> None:
        if event.type == EventType.ASSESSMENT_COMPLETE:
            await self._handle_assessment(event)
        elif event.type == EventType.STUDENT_MESSAGE:
            await self._handle_student_message(event)
        elif event.type == EventType.ENGAGEMENT_ALERT:
            await self._handle_engagement_alert(event)

    async def _handle_assessment(self, event: Event) -> None:
        """根据评估结果调整教学策略。"""
        if event.data.get("feedback_only"):
            return

        learner_id = event.learner_id
        knowledge_id = event.data.get("knowledge_id", "")
        mastery = event.data.get("mastery", 0.0)
        level = event.data.get("level", "beginner")
        is_correct = event.data.get("is_correct")

        prompt_template = SOCRATIC_PROMPTS.get(level, SOCRATIC_PROMPTS["beginner"])

        if is_correct is False:
            attempt_key = f"{learner_id}:{knowledge_id}"
            attempts = self._student_attempts.get(attempt_key, 0) + 1
            self._student_attempts[attempt_key] = attempts

            if attempts >= 2:
                await self.emit(
                    EventType.HINT_NEEDED,
                    learner_id,
                    {
                        "knowledge_id": knowledge_id,
                        "mastery": mastery,
                        "attempts": attempts,
                        "level": level,
                    },
                )
                return

        response = await self._generate_teaching_response(
            event.learner_id, knowledge_id, level, mastery, is_correct, event.data.get("question", "")
        )

        await self.emit(
            EventType.TEACHING_RESPONSE,
            learner_id,
            {
                "knowledge_id": knowledge_id,
                "response": response,
                "teaching_style": "socratic",
                "difficulty_level": level,
                "prompt_template_used": level,
            },
        )

    async def _generate_teaching_response(
        self,
        learner_id: str,
        knowledge_id: str,
        level: str,
        mastery: float,
        is_correct: bool | None,
        question: str,
    ) -> str:
        """
        生成教学回复。

        优先调用LLM生成个性化苏格拉底式回复，
        LLM不可用时降级到模板回复。
        """
        llm = get_llm_service()

        if llm.is_available:
            try:
                return await self._call_llm_for_response(
                    llm, learner_id, knowledge_id, level, mastery, is_correct, question
                )
            except Exception:
                logger.exception("LLM call failed")
                return (
                    "模型调用失败，请到「模型设置」检查 API Key、Base URL 和模型名称。"
                    "配置连通后，我会继续基于当前知识点进行真实辅导。"
                )

        # Fallback: 使用模板
        return self._template_response(knowledge_id, level, mastery, is_correct, question)

    async def _call_llm_for_response(
        self,
        llm,
        learner_id: str,
        knowledge_id: str,
        level: str,
        mastery: float,
        is_correct: bool | None,
        question: str,
    ) -> str:
        """调用LLM生成教学回复。"""
        system_prompt = SOCRATIC_PROMPTS.get(level, SOCRATIC_PROMPTS["beginner"])
        name = knowledge_label(knowledge_id)

        if is_correct is True:
            user_msg = (
                f"学生刚刚答对了「{name}」的题目，当前掌握度{mastery:.0%}。"
                f"请用苏格拉底式提问引导学生深入理解，不要直接给答案。"
            )
        elif is_correct is False:
            user_msg = (
                f"学生刚刚答错了「{name}」的题目，当前掌握度{mastery:.0%}。"
                f"请用引导性问题帮助学生分析错误原因，不要直接告诉答案。"
            )
        else:
            user_msg = (
                f"当前知识点：{name}\n"
                f"学生当前掌握度：{mastery:.0%}\n"
                f"学生刚刚说：{question}\n"
                "请只回应学生刚刚这句话。可以承接上文，但不要重复之前已经说过的内容。"
            )

        messages = [
            {"role": "system", "content": system_prompt + "\n请保持自然对话，避免机械复述题目或历史回复。"},
            *self._get_recent_history(learner_id, knowledge_id),
            {"role": "user", "content": user_msg},
        ]

        result = await llm.chat(messages, temperature=0.7, max_tokens=300)
        if result:
            return result

        raise RuntimeError("LLM returned empty response")

    def _template_response(
        self,
        knowledge_id: str,
        level: str,
        mastery: float,
        is_correct: bool | None,
        question: str,
    ) -> str:
        """模板fallback回复。"""
        if is_correct is True:
            template = _FALLBACK_TEMPLATES["correct"]
        elif is_correct is False:
            template = _FALLBACK_TEMPLATES["incorrect"]
        else:
            template = _FALLBACK_TEMPLATES["question"]

        return template.format(
            knowledge_id=knowledge_label(knowledge_id),
            mastery=mastery,
            question=question,
        )

    async def _handle_student_message(self, event: Event) -> None:
        """处理学生消息。"""
        learner_id = event.learner_id
        message = event.data.get("message", "")
        knowledge_id = event.data.get("knowledge_id", "general")

        model = self.get_learner_model(learner_id)
        state = model.get_state(knowledge_id)

        self._append_history(learner_id, knowledge_id, "user", message)

        response = await self._generate_teaching_response(
            learner_id, knowledge_id, state.level.value, state.mastery, None, message
        )

        self._append_history(learner_id, knowledge_id, "assistant", response)

        await self.emit(
            EventType.TEACHING_RESPONSE,
            learner_id,
            {
                "knowledge_id": knowledge_id,
                "response": response,
                "teaching_style": "socratic",
                "difficulty_level": state.level.value,
            },
        )

    def _history_key(self, learner_id: str, knowledge_id: str) -> str:
        return f"{learner_id}:{knowledge_id}"

    def _append_history(self, learner_id: str, knowledge_id: str, role: str, content: str) -> None:
        key = self._history_key(learner_id, knowledge_id)
        history = self._conversation_history.setdefault(key, [])
        history.append({"role": role, "content": content})
        self._conversation_history[key] = history[-8:]

    def _get_recent_history(self, learner_id: str, knowledge_id: str) -> list[dict[str, str]]:
        return self._conversation_history.get(self._history_key(learner_id, knowledge_id), [])[-6:]

    def replace_conversation_history(
        self, learner_id: str, knowledge_id: str, history: list[dict[str, str]]
    ) -> None:
        normalized = [
            {"role": item["role"], "content": item["content"]}
            for item in history
            if item.get("role") in {"user", "assistant"} and item.get("content")
        ]
        self._conversation_history[self._history_key(learner_id, knowledge_id)] = normalized[-8:]

    def clear_conversation(self, learner_id: str) -> None:
        prefix = f"{learner_id}:"
        for key in list(self._conversation_history):
            if key.startswith(prefix):
                self._conversation_history.pop(key, None)

    async def _handle_engagement_alert(self, event: Event) -> None:
        """响应Engagement Agent的警报，调整教学难度。"""
        alert_type = event.data.get("alert_type", "")
        if alert_type == "frustration":
            await self.emit(
                EventType.DIFFICULTY_ADJUSTED,
                event.learner_id,
                {
                    "action": "decrease",
                    "reason": "检测到学生挫败感",
                    "message": "我注意到你可能遇到了困难，让我们换一个角度来看这个问题，从更简单的地方开始。",
                },
            )
        elif alert_type == "boredom":
            await self.emit(
                EventType.DIFFICULTY_ADJUSTED,
                event.learner_id,
                {
                    "action": "increase",
                    "reason": "检测到学生可能感到无聊",
                    "message": "看起来这对你来说太简单了！让我给你一个更有挑战性的问题。",
                },
            )
