"""
FastAPI 应用入口。

启动方式：
    cd python/
    python -m api.main
    或
    uvicorn api.main:app --reload --port 8000
"""

import logging
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from api.websocket import ws_router
from api.orchestrator import AgentOrchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    stream=sys.stdout,
)

logger = logging.getLogger(__name__)
orchestrator: AgentOrchestrator | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global orchestrator

    # 尝试初始化数据库（非阻塞，失败则使用内存模式）
    try:
        from core.database import get_db_manager
        db = await get_db_manager()
        if db.is_available:
            logger.info("Database persistence enabled")
        else:
            logger.info("Database unavailable, using in-memory mode")
    except Exception:
        logger.info("Database initialization skipped, using in-memory mode")

    orchestrator = AgentOrchestrator()
    app.state.orchestrator = orchestrator
    logger.info("Agent orchestrator started with 5 agents")
    yield

    # 关闭数据库连接
    try:
        from core.database import get_db_manager
        db = await get_db_manager()
        await db.close()
    except Exception:
        pass

    logger.info("Shutting down")


app = FastAPI(
    title="多Agent智能教育系统",
    description=(
        "5-Agent Mesh+事件驱动架构的个性化学习系统。\n\n"
        "**Agent列表：**\n"
        "- Assessment Agent：知识点评估（BKT贝叶斯知识追踪）\n"
        "- Tutor Agent：苏格拉底式教学（LLM驱动）\n"
        "- Curriculum Agent：学习路径规划（SM-2间隔重复）\n"
        "- Hint Agent：分级提示（LLM驱动）\n"
        "- Engagement Agent：互动监测\n\n"
        "**特性：**\n"
        "- 支持OpenAI/MiniMax LLM\n"
        "- PostgreSQL持久化（可选）\n"
        "- WebSocket实时通信\n"
        "- 事件溯源"
    ),
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")
app.include_router(ws_router)


@app.get("/")
async def root():
    """根路径重定向到API文档。"""
    return {
        "service": "多Agent智能教育系统",
        "version": "1.1.0",
        "docs": "/docs",
        "api": "/api/v1",
        "health": "/api/v1/health",
        "agents": ["Assessment", "Tutor", "Curriculum", "Hint", "Engagement"],
    }

if __name__ == "__main__":
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
