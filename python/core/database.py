"""
数据库持久化层 -- SQLAlchemy ORM 模型和会话管理。

面试要点：
- 为什么需要持久化？服务重启后学生学习进度不能丢失
- SQLAlchemy的优势：ORM抽象、支持多种数据库、异步支持
- 会话管理：async session + context manager 确保连接正确释放
"""

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import Column, String, Float, Integer, DateTime, JSON, Boolean, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from config.settings import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


class LearnerStateDB(Base):
    """学习者知识点状态表。"""
    __tablename__ = "learner_states"

    id = Column(Integer, primary_key=True, autoincrement=True)
    learner_id = Column(String(64), nullable=False, index=True)
    knowledge_id = Column(String(64), nullable=False, index=True)
    mastery = Column(Float, default=0.1)
    alpha = Column(Float, default=1.0)
    beta = Column(Float, default=9.0)
    attempts = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    streak = Column(Integer, default=0)
    last_attempt = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "learner_id": self.learner_id,
            "knowledge_id": self.knowledge_id,
            "mastery": self.mastery,
            "alpha": self.alpha,
            "beta": self.beta,
            "attempts": self.attempts,
            "correct_count": self.correct_count,
            "streak": self.streak,
            "last_attempt": self.last_attempt.isoformat() if self.last_attempt else None,
        }


class EventHistoryDB(Base):
    """事件历史表（用于事件溯源和审计）。"""
    __tablename__ = "event_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(String(64), nullable=False, unique=True, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    source = Column(String(64), nullable=False)
    learner_id = Column(String(64), nullable=False, index=True)
    data = Column(JSON, default=dict)
    correlation_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=datetime.now, index=True)


class ReviewItemDB(Base):
    """间隔重复复习条目表。"""
    __tablename__ = "review_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    learner_id = Column(String(64), nullable=False, index=True)
    knowledge_id = Column(String(64), nullable=False, index=True)
    easiness_factor = Column(Float, default=2.5)
    interval_days = Column(Integer, default=0)
    repetition = Column(Integer, default=0)
    next_review = Column(DateTime, nullable=True)
    last_review = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class DatabaseManager:
    """数据库连接管理器。"""

    def __init__(self):
        self._engine = None
        self._session_factory = None
        self._initialized = False

    async def initialize(self) -> None:
        """初始化数据库连接和表结构。"""
        try:
            self._engine = create_async_engine(
                settings.database_url,
                echo=False,
                pool_size=5,
                max_overflow=10,
            )
            self._session_factory = async_sessionmaker(
                self._engine, class_=AsyncSession, expire_on_commit=False
            )
            # 创建表（如果不存在）
            async with self._engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            self._initialized = True
            logger.info("Database initialized successfully")
        except Exception:
            logger.exception("Failed to initialize database, falling back to in-memory mode")
            self._initialized = False

    def get_session(self) -> AsyncSession | None:
        """获取数据库会话。"""
        if not self._initialized or not self._session_factory:
            return None
        return self._session_factory()

    @property
    def is_available(self) -> bool:
        return self._initialized

    async def close(self) -> None:
        """关闭数据库连接。"""
        if self._engine:
            await self._engine.dispose()
            logger.info("Database connection closed")


class LearnerRepository:
    """学习者数据仓库 -- 封装数据库CRUD操作。"""

    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager

    async def save_learner_state(
        self, learner_id: str, knowledge_id: str, state_data: dict
    ) -> None:
        """保存或更新学习者知识点状态。"""
        session = self.db.get_session()
        if not session:
            return
        try:
            async with session:
                # 查找现有记录
                from sqlalchemy import select
                result = await session.execute(
                    select(LearnerStateDB).where(
                        LearnerStateDB.learner_id == learner_id,
                        LearnerStateDB.knowledge_id == knowledge_id,
                    )
                )
                existing = result.scalar_one_or_none()

                if existing:
                    # 更新
                    for key, value in state_data.items():
                        if hasattr(existing, key) and key not in ("learner_id", "knowledge_id"):
                            setattr(existing, key, value)
                    existing.updated_at = datetime.now()
                else:
                    # 创建
                    new_state = LearnerStateDB(
                        learner_id=learner_id,
                        knowledge_id=knowledge_id,
                        **{k: v for k, v in state_data.items()
                           if hasattr(LearnerStateDB, k) and k not in ("id", "learner_id", "knowledge_id")}
                    )
                    session.add(new_state)

                await session.commit()
        except Exception:
            logger.exception("Failed to save learner state for %s/%s", learner_id, knowledge_id)

    async def load_learner_states(self, learner_id: str) -> list[dict]:
        """加载学习者所有知识点状态。"""
        session = self.db.get_session()
        if not session:
            return []
        try:
            async with session:
                from sqlalchemy import select
                result = await session.execute(
                    select(LearnerStateDB).where(LearnerStateDB.learner_id == learner_id)
                )
                rows = result.scalars().all()
                return [row.to_dict() for row in rows]
        except Exception:
            logger.exception("Failed to load learner states for %s", learner_id)
            return []

    async def save_event(self, event_data: dict) -> None:
        """保存事件到历史表。"""
        session = self.db.get_session()
        if not session:
            return
        try:
            async with session:
                event_record = EventHistoryDB(**event_data)
                session.add(event_record)
                await session.commit()
        except Exception:
            logger.exception("Failed to save event")

    async def get_events(
        self, learner_id: str, event_type: str | None = None, limit: int = 50
    ) -> list[dict]:
        """查询事件历史。"""
        session = self.db.get_session()
        if not session:
            return []
        try:
            async with session:
                from sqlalchemy import select
                query = select(EventHistoryDB).where(
                    EventHistoryDB.learner_id == learner_id
                )
                if event_type:
                    query = query.where(EventHistoryDB.event_type == event_type)
                query = query.order_by(EventHistoryDB.created_at.desc()).limit(limit)
                result = await session.execute(query)
                rows = result.scalars().all()
                return [
                    {
                        "event_id": r.event_id,
                        "event_type": r.event_type,
                        "source": r.source,
                        "data": r.data,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    }
                    for r in rows
                ]
        except Exception:
            logger.exception("Failed to get events for %s", learner_id)
            return []

    async def save_review_item(self, learner_id: str, knowledge_id: str, item_data: dict) -> None:
        """保存或更新复习条目。"""
        session = self.db.get_session()
        if not session:
            return
        try:
            async with session:
                from sqlalchemy import select
                result = await session.execute(
                    select(ReviewItemDB).where(
                        ReviewItemDB.learner_id == learner_id,
                        ReviewItemDB.knowledge_id == knowledge_id,
                    )
                )
                existing = result.scalar_one_or_none()

                if existing:
                    for key, value in item_data.items():
                        if hasattr(existing, key) and key not in ("id", "learner_id", "knowledge_id"):
                            setattr(existing, key, value)
                    existing.updated_at = datetime.now()
                else:
                    new_item = ReviewItemDB(
                        learner_id=learner_id,
                        knowledge_id=knowledge_id,
                        **{k: v for k, v in item_data.items()
                           if hasattr(ReviewItemDB, k) and k not in ("id", "learner_id", "knowledge_id")}
                    )
                    session.add(new_item)

                await session.commit()
        except Exception:
            logger.exception("Failed to save review item for %s/%s", learner_id, knowledge_id)

    async def load_review_items(self, learner_id: str) -> list[dict]:
        """加载学习者所有复习条目。"""
        session = self.db.get_session()
        if not session:
            return []
        try:
            async with session:
                from sqlalchemy import select
                result = await session.execute(
                    select(ReviewItemDB).where(ReviewItemDB.learner_id == learner_id)
                )
                rows = result.scalars().all()
                return [
                    {
                        "knowledge_id": r.knowledge_id,
                        "easiness_factor": r.easiness_factor,
                        "interval_days": r.interval_days,
                        "repetition": r.repetition,
                        "next_review": r.next_review,
                        "last_review": r.last_review,
                    }
                    for r in rows
                ]
        except Exception:
            logger.exception("Failed to load review items for %s", learner_id)
            return []


# 全局单例
_db_manager: DatabaseManager | None = None
_learner_repo: LearnerRepository | None = None


async def get_db_manager() -> DatabaseManager:
    """获取数据库管理器单例。"""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
        await _db_manager.initialize()
    return _db_manager


async def get_learner_repository() -> LearnerRepository:
    """获取学习者数据仓库单例。"""
    global _learner_repo
    if _learner_repo is None:
        db = await get_db_manager()
        _learner_repo = LearnerRepository(db)
    return _learner_repo
