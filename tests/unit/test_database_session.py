"""Unit tests for process-wide engine/sessionmaker caching in src.database."""

import os
import tempfile
import threading
import time
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine

import src.database as database
from src.database.models import Base


@pytest.fixture(autouse=True)
def reset_db_cache():
    """Ensure cached engine/sessionmaker state never leaks between tests."""
    database.dispose_engine()
    yield
    database.dispose_engine()


@pytest.fixture()
def temp_engine():
    """Create a real file-backed SQLite engine without touching ./database/bot.db."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(
        f"sqlite:///{path}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()
    if os.path.exists(path):
        os.remove(path)


def test_repeated_get_session_calls_share_same_bind(monkeypatch, temp_engine):
    mock_init = Mock(return_value=temp_engine)
    monkeypatch.setattr("src.database.init_db", mock_init)

    s1 = database.get_session()
    s2 = database.get_session()
    try:
        assert s1.get_bind() is s2.get_bind()
        assert s1.get_bind() is temp_engine
    finally:
        s1.close()
        s2.close()


def test_init_db_runs_only_once_across_repeated_calls(monkeypatch, temp_engine):
    mock_init = Mock(return_value=temp_engine)
    monkeypatch.setattr("src.database.init_db", mock_init)

    sessions = [database.get_session() for _ in range(3)]
    try:
        assert mock_init.call_count == 1
        assert database.get_engine() is temp_engine
        assert mock_init.call_count == 1
    finally:
        for session in sessions:
            session.close()


def test_concurrent_first_calls_initialize_once(monkeypatch, temp_engine):
    def delayed_init():
        time.sleep(0.05)
        return temp_engine

    mock_init = Mock(side_effect=delayed_init)
    monkeypatch.setattr("src.database.init_db", mock_init)

    num_threads = 8
    barrier = threading.Barrier(num_threads)
    binds = []
    errors = []
    results_lock = threading.Lock()

    def worker():
        try:
            barrier.wait()
            session = database.get_session()
            try:
                bind = session.get_bind()
            finally:
                session.close()
            with results_lock:
                binds.append(bind)
        except Exception as exc:
            with results_lock:
                errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(num_threads)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert all(not thread.is_alive() for thread in threads)
    assert errors == []
    assert mock_init.call_count == 1
    assert len(binds) == num_threads
    assert all(bind is temp_engine for bind in binds)


def test_explicit_engine_does_not_call_init_db_or_populate_cache(
    monkeypatch, temp_engine
):
    mock_init = Mock(return_value=temp_engine)
    monkeypatch.setattr("src.database.init_db", mock_init)

    session = database.get_session(temp_engine)
    try:
        assert session.get_bind() is temp_engine
        assert mock_init.call_count == 0
        assert database._engine is None
        assert database._SessionLocal is None
    finally:
        session.close()


def test_failed_init_db_leaves_cache_empty_for_retry(monkeypatch, temp_engine):
    mock_init = Mock(side_effect=[RuntimeError("transient failure"), temp_engine])
    monkeypatch.setattr("src.database.init_db", mock_init)

    with pytest.raises(RuntimeError, match="transient failure"):
        database.get_session()

    assert database._engine is None
    assert database._SessionLocal is None

    session = database.get_session()
    try:
        assert session.get_bind() is temp_engine
        assert mock_init.call_count == 2
    finally:
        session.close()
