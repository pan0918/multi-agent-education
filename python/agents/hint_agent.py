"""
Hint Agent（提示Agent）-- 分级提示策略。

核心职责：
1. 收到提示请求后，根据学生尝试次数和mastery决定提示级别
2. 三级提示：暗示(Metacognitive) → 引导(Scaffolding) → 直接答案(Targeted)
3. 目标：85%的情况使用暗示或引导，仅15%给直接答案

面试要点：
- 分级提示的教育学依据：Vygotsky的最近发展区(ZPD)理论
- 为什么不直接给答案？研究表明引导式学习的记忆保留率是被动学习的3倍
- 提示级别如何决定？综合考虑尝试次数、mastery、时间消耗
- LLM集成：调用LLM生成个性化提示，带fallback机制
"""

import logging
import random

from .base_agent import BaseAgent
from core.event_bus import Event, EventType
from core.llm_service import get_llm_service
from agents.tutor_agent import knowledge_label

logger = logging.getLogger(__name__)


class HintLevel:
    METACOGNITIVE = 1  # 暗示：引导学生反思思路
    SCAFFOLDING = 2  # 引导：给出关键步骤提示
    TARGETED = 3  # 直接：给出答案或具体解法


HINT_TEMPLATES = {
    HintLevel.METACOGNITIVE: {
        "description": "元认知暗示 - 引导学生反思自己的思考过程",
        "templates": [
            "想一想，这道题的题目里有哪些关键信息？你有没有全部用上？",
            "你能把这道题和之前学过的哪个类型联系起来吗？",
            "试试从结果反推，如果答案是XX，那过程应该是什么样的？",
            "画个图或者列个表，把已知条件整理一下，也许能看出规律。",
            "这道题有没有更简单的特殊情况？先从特殊情况入手试试。",
        ],
    },
    HintLevel.SCAFFOLDING: {
        "description": "脚手架引导 - 给出关键步骤但不给答案",
        "templates": [
            "这道题的关键是用到{concept}。你记得{concept}的公式/定义吗？",
            "第一步：先{step1}。第二步：然后{step2}。你试试看能不能完成。",
            "提示：答案和{hint_value}有关。试着从这个方向思考。",
            "这道题和{similar_problem}很像。回忆一下那道题是怎么做的？",
        ],
    },
    HintLevel.TARGETED: {
        "description": "直接提示 - 给出具体解法（仅在多次尝试后使用）",
        "templates": [
            "好的，这道题的解法是：{solution_steps}。\n关键点是{key_point}。\n建议你自己重新做一遍，确保理解了。",
        ],
    },
}

# 模板fallback：当LLM不可用时使用
_FALLBACK_HINTS = {
    HintLevel.METACOGNITIVE: [
        "💡 想一想，这道题考查的核心概念是什么？你有没有把所有已知条件都用上？",
        "💡 试试换个角度思考：如果从结论出发反推，需要什么条件？",
        "💡 画个图或列个表，把题目信息整理一下，也许思路就清晰了。",
        "💡 这道题和你之前做过的哪道题类似？回忆一下那道题的解法。",
        "💡 先考虑一个更简单的情况，比如用具体数字代替，看看规律。",
    ],
    HintLevel.SCAFFOLDING: [
        "📝 这道题的关键是理解「{knowledge_id}」的核心概念。\n"
        "第一步：先分析题目中的已知条件。\n"
        "第二步：找出条件之间的关系。\n"
        "试着完成这两步，看看能不能找到思路。",
        "📝 提示：这道题需要用到「{knowledge_id}」的相关公式。\n"
        "回忆一下这个公式的内容，然后把题目中的数据代入。",
    ],
    HintLevel.TARGETED: [
        "📖 让我来帮你梳理一下解题思路：\n"
        "1. 首先明确题目要求什么\n"
        "2. 然后列出所有已知条件\n"
        "3. 找到条件和结论之间的桥梁\n"
        "4. 按步骤求解\n"
        "这次我给了详细指导，但请你一定要自己重做一遍。\n"
        "建议复习完后再做2道同类型的练习巩固。",
    ],
}


class HintAgent(BaseAgent):
    """提示Agent：实现分级提示策略。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._hint_history: dict[str, int] = {}

    @property
    def subscribed_events(self) -> list[EventType]:
        return [EventType.HINT_NEEDED]

    async def handle_event(self, event: Event) -> None:
        if event.type == EventType.HINT_NEEDED:
            await self._provide_hint(event)

    def _determine_hint_level(
        self, learner_id: str, knowledge_id: str, mastery: float, attempts: int
    ) -> int:
        """
        决定提示级别的策略。

        规则：
        - 第1-2次尝试 → Level 1（元认知暗示）
        - 第3-4次尝试 → Level 2（脚手架引导）
        - 第5次及以上 → Level 3（直接提示）
        - mastery极低(< 0.15) 且 attempts >= 3 → 提前升级到 Level 3

        目标：85%使用Level 1-2，15%使用Level 3
        """
        key = f"{learner_id}:{knowledge_id}"
        hint_count = self._hint_history.get(key, 0)

        if mastery < 0.15 and attempts >= 3:
            return HintLevel.TARGETED

        if hint_count <= 1:
            return HintLevel.METACOGNITIVE
        elif hint_count <= 3:
            return HintLevel.SCAFFOLDING
        else:
            return HintLevel.TARGETED

    async def _provide_hint(self, event: Event) -> None:
        """生成并发送分级提示。"""
        learner_id = event.learner_id
        knowledge_id = event.data.get("knowledge_id", "")
        mastery = event.data.get("mastery", 0.0)
        attempts = event.data.get("attempts", 1)

        level = self._determine_hint_level(learner_id, knowledge_id, mastery, attempts)

        key = f"{learner_id}:{knowledge_id}"
        self._hint_history[key] = self._hint_history.get(key, 0) + 1

        hint_text = await self._generate_hint(knowledge_id, level, mastery, attempts)

        level_names = {
            HintLevel.METACOGNITIVE: "metacognitive",
            HintLevel.SCAFFOLDING: "scaffolding",
            HintLevel.TARGETED: "targeted",
        }

        logger.info(
            "[HintAgent] learner=%s, kp=%s, level=%s (%d/%d)",
            learner_id,
            knowledge_id,
            level_names[level],
            self._hint_history[key],
            attempts,
        )

        await self.emit(
            EventType.HINT_RESPONSE,
            learner_id,
            {
                "knowledge_id": knowledge_id,
                "hint_level": level,
                "hint_level_name": level_names[level],
                "hint_text": hint_text,
                "hint_count": self._hint_history[key],
                "description": HINT_TEMPLATES[level]["description"],
            },
        )

    async def _generate_hint(
        self, knowledge_id: str, level: int, mastery: float, attempts: int
    ) -> str:
        """
        生成提示文本。

        优先调用LLM生成个性化提示，
        LLM不可用时降级到模板提示（随机选择，填充占位符）。
        """
        llm = get_llm_service()

        if llm.is_available:
            try:
                return await self._call_llm_for_hint(
                    llm, knowledge_id, level, mastery, attempts
                )
            except Exception:
                logger.exception("LLM hint call failed")
                return (
                    "模型调用失败，请到「模型设置」检查 API Key、Base URL 和模型名称。"
                    "配置连通后，我会继续给出针对当前知识点的分级提示。"
                )

        # Fallback: 使用模板
        return self._template_hint(knowledge_id, level)

    async def _call_llm_for_hint(
        self, llm, knowledge_id: str, level: int, mastery: float, attempts: int
    ) -> str:
        """调用LLM生成提示。"""
        name = knowledge_label(knowledge_id)
        level_descriptions = {
            HintLevel.METACOGNITIVE: "元认知暗示（只给方向性引导，不给具体内容）",
            HintLevel.SCAFFOLDING: "脚手架引导（给出关键步骤但不给最终答案）",
            HintLevel.TARGETED: "直接提示（给出详细解题思路）",
        }

        system_prompt = (
            f"你是一位数学辅导老师，正在帮助学生学习「{name}」。\n"
            f"学生当前掌握度：{mastery:.0%}，已尝试{attempts}次。\n"
            f"你需要给出{level_descriptions[level]}。\n"
            f"要求：\n"
            f"1. 回复简洁明了，控制在80字以内\n"
            f"2. 不要直接给出完整答案（除非是Level 3）\n"
            f"3. 用鼓励的语气\n"
            f"4. 结合「{name}」的具体内容"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请给出一个关于「{name}」的提示。"},
        ]

        result = await llm.chat(messages, temperature=0.8, max_tokens=200)
        if result:
            return result

        raise RuntimeError("LLM returned empty hint")

    def _template_hint(self, knowledge_id: str, level: int) -> str:
        """模板fallback提示，随机选择并填充占位符。"""
        templates = _FALLBACK_HINTS.get(level, _FALLBACK_HINTS[HintLevel.METACOGNITIVE])
        template = random.choice(templates)
        return template.format(knowledge_id=knowledge_label(knowledge_id))
