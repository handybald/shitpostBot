"""Unit tests for SQLite parent-directory creation in src.database.init_db (BOT-031)."""

from __future__ import annotations

from sqlalchemy import inspect

from src.database import _ensure_sqlite_parent_dir, init_db


def test_init_db_creates_missing_parent_directory(tmp_path):
    db_dir = tmp_path / "missing" / "nested"
    db_file = db_dir / "bot.db"
    assert not db_dir.exists()

    engine = init_db(database_url=f"sqlite:///{db_file}")
    try:
        assert db_dir.is_dir()
        assert db_file.is_file()
        tables = set(inspect(engine).get_table_names())
        assert "scheduled_posts" in tables
        assert "generated_reels" in tables
    finally:
        engine.dispose()


def test_init_db_in_memory_and_bare_sqlite_create_no_directories(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    for url in ("sqlite:///:memory:", "sqlite://"):
        engine = init_db(database_url=url)
        try:
            tables = set(inspect(engine).get_table_names())
            assert "scheduled_posts" in tables
        finally:
            engine.dispose()

    assert list(tmp_path.iterdir()) == []


def test_ensure_sqlite_parent_dir_ignores_non_sqlite_and_uri_urls(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    _ensure_sqlite_parent_dir("postgresql://u@h/db")
    _ensure_sqlite_parent_dir("sqlite:///file:memdb1?mode=memory&cache=shared")
    _ensure_sqlite_parent_dir("sqlite:///:memory:")
    _ensure_sqlite_parent_dir("sqlite://")

    assert list(tmp_path.iterdir()) == []


def test_init_db_relative_sqlite_url_creates_parent_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    expected_db = tmp_path / "database" / "bot.db"
    assert not expected_db.parent.exists()

    engine = init_db(database_url="sqlite:///./database/bot.db")
    try:
        assert expected_db.is_file()
        tables = set(inspect(engine).get_table_names())
        assert "scheduled_posts" in tables
    finally:
        engine.dispose()
