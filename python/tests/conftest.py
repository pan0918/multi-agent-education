"""Pytest 配置文件。"""

import sys
from pathlib import Path

import pytest

# 将 python/ 目录加入 Python 路径
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture(autouse=True)
def isolate_learning_record_store(tmp_path):
    """每个测试使用独立学习记录文件，避免持久化状态互相污染。"""
    import core.learning_records as learning_records

    previous = learning_records._default_store
    learning_records._default_store = learning_records.LearningRecordStore(
        tmp_path / "learning_records.json"
    )
    try:
        yield
    finally:
        learning_records._default_store = previous
