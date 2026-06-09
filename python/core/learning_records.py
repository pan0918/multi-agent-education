"""File-backed learning records for conversations and progress snapshots."""

import asyncio
import json
import uuid
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_STORE_PATH = Path(__file__).resolve().parents[1] / "data" / "learning_records.json"


class LearningRecordStore:
    """Small durable store used when the app runs without external databases."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path or DEFAULT_STORE_PATH)
        self._lock = asyncio.Lock()

    async def create_session(
        self,
        learner_id: str,
        knowledge_id: str,
        title: str | None = None,
    ) -> dict[str, Any]:
        async with self._lock:
            data = self._read()
            now = _now()
            session = {
                "id": str(uuid.uuid4()),
                "learner_id": learner_id,
                "knowledge_id": knowledge_id,
                "title": title or _default_title(knowledge_id),
                "created_at": now,
                "updated_at": now,
                "message_count": 0,
                "latest_message": "",
                "latest_progress": None,
            }
            data["sessions"].append(session)
            self._write(data)
            return deepcopy(session)

    async def ensure_session(
        self,
        learner_id: str,
        knowledge_id: str,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        async with self._lock:
            data = self._read()
            session = _find_session(data, learner_id, session_id) if session_id else None
            if session:
                session["knowledge_id"] = knowledge_id or session.get("knowledge_id", "")
                session["updated_at"] = _now()
                self._write(data)
                return deepcopy(session)

            now = _now()
            session = {
                "id": str(uuid.uuid4()),
                "learner_id": learner_id,
                "knowledge_id": knowledge_id,
                "title": _default_title(knowledge_id),
                "created_at": now,
                "updated_at": now,
                "message_count": 0,
                "latest_message": "",
                "latest_progress": None,
            }
            data["sessions"].append(session)
            self._write(data)
            return deepcopy(session)

    async def list_sessions(self, learner_id: str) -> list[dict[str, Any]]:
        async with self._lock:
            data = self._read()
            sessions = [deepcopy(s) for s in data["sessions"] if s.get("learner_id") == learner_id]
            return sorted(sessions, key=lambda item: item.get("updated_at", ""), reverse=True)

    async def get_session(self, learner_id: str, session_id: str) -> dict[str, Any]:
        async with self._lock:
            data = self._read()
            session = _find_session(data, learner_id, session_id)
            if not session:
                raise KeyError(session_id)

            messages = [
                deepcopy(m)
                for m in data["messages"]
                if m.get("learner_id") == learner_id and m.get("session_id") == session_id
            ]
            snapshots = [
                deepcopy(s)
                for s in data["progress_snapshots"]
                if s.get("learner_id") == learner_id and s.get("session_id") == session_id
            ]
            messages.sort(key=lambda item: item.get("timestamp", ""))
            snapshots.sort(key=lambda item: item.get("created_at", ""))
            return {**deepcopy(session), "messages": messages, "progress_snapshots": snapshots}

    async def add_message(
        self,
        session_id: str,
        learner_id: str,
        role: str,
        content: str,
        knowledge_id: str,
        *,
        timestamp: str | None = None,
        agent_source: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self._lock:
            data = self._read()
            session = _find_session(data, learner_id, session_id)
            if not session:
                raise KeyError(session_id)

            message = {
                "id": str(uuid.uuid4()),
                "session_id": session_id,
                "learner_id": learner_id,
                "role": role,
                "content": content,
                "timestamp": timestamp or _now(),
                "knowledge_id": knowledge_id,
                "agent_source": agent_source,
                "metadata": metadata or {},
            }
            data["messages"].append(message)
            session["knowledge_id"] = knowledge_id or session.get("knowledge_id", "")
            session["updated_at"] = message["timestamp"]
            session["message_count"] = int(session.get("message_count") or 0) + 1
            session["latest_message"] = content[:120]
            if role == "user" and (not session.get("title") or session["title"].startswith("学习会话")):
                session["title"] = content[:28]
            self._write(data)
            return deepcopy(message)

    async def add_progress_snapshot(
        self,
        session_id: str,
        learner_id: str,
        progress: dict[str, Any],
        *,
        reason: str = "interaction",
    ) -> dict[str, Any]:
        async with self._lock:
            data = self._read()
            session = _find_session(data, learner_id, session_id)
            if not session:
                raise KeyError(session_id)

            snapshot = {
                "id": str(uuid.uuid4()),
                "session_id": session_id,
                "learner_id": learner_id,
                "created_at": _now(),
                "reason": reason,
                "progress": progress,
            }
            data["progress_snapshots"].append(snapshot)
            session["updated_at"] = snapshot["created_at"]
            session["latest_progress"] = progress.get("progress")
            self._write(data)
            return deepcopy(snapshot)

    async def save_learner_model(self, learner_id: str, model_data: dict[str, Any]) -> None:
        async with self._lock:
            data = self._read()
            data["learner_models"][learner_id] = model_data
            self._write(data)

    async def load_learner_model(self, learner_id: str) -> dict[str, Any] | None:
        async with self._lock:
            data = self._read()
            model_data = data["learner_models"].get(learner_id)
            return deepcopy(model_data) if model_data else None

    async def clear_learner(self, learner_id: str) -> None:
        """Remove all file-backed learning records for one learner."""
        async with self._lock:
            data = self._read()
            data["sessions"] = [
                session for session in data["sessions"] if session.get("learner_id") != learner_id
            ]
            data["messages"] = [
                message for message in data["messages"] if message.get("learner_id") != learner_id
            ]
            data["progress_snapshots"] = [
                snapshot
                for snapshot in data["progress_snapshots"]
                if snapshot.get("learner_id") != learner_id
            ]
            data["learner_models"].pop(learner_id, None)
            self._write(data)

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return _empty_store()
        try:
            with self.path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return _empty_store()

        base = _empty_store()
        for key in base:
            if isinstance(data.get(key), type(base[key])):
                base[key] = data[key]
        return base

    def _write(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(f"{self.path.suffix}.tmp")
        with tmp_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        tmp_path.replace(self.path)


_default_store: LearningRecordStore | None = None


def get_learning_record_store() -> LearningRecordStore:
    global _default_store
    if _default_store is None:
        _default_store = LearningRecordStore()
    return _default_store


def _empty_store() -> dict[str, Any]:
    return {
        "sessions": [],
        "messages": [],
        "progress_snapshots": [],
        "learner_models": {},
    }


def _find_session(data: dict[str, Any], learner_id: str, session_id: str | None) -> dict[str, Any] | None:
    for session in data["sessions"]:
        if session.get("id") == session_id and session.get("learner_id") == learner_id:
            return session
    return None


def _default_title(knowledge_id: str) -> str:
    return f"学习会话 · {knowledge_id or 'general'}"


def _now() -> str:
    return datetime.now().isoformat()
