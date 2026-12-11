"""Verifies the Alembic migration path is non-destructive: an existing
pre-issue-#2 database gets the new scheduled_posts columns added without
losing any existing rows, and the whole thing is idempotent.
"""

import os
import sqlite3
import tempfile

from sqlalchemy import inspect, text

from src.database import init_db


def _create_pre_issue_2_schema(path: str) -> None:
    """Recreate the exact scheduled_posts/generated_reels schema that
    existed before issue #2, with one populated row, simulating a real
    deployed database/bot.db predating this change."""
    conn = sqlite3.connect(path)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE generated_reels (
            id INTEGER PRIMARY KEY, video_id INTEGER NOT NULL REFERENCES videos(id),
            music_id INTEGER NOT NULL REFERENCES music(id),
            quote_id INTEGER REFERENCES quotes(id), output_path VARCHAR(500) NOT NULL, caption TEXT, duration FLOAT,
            status VARCHAR(50) DEFAULT 'pending', render_time FLOAT, file_size INTEGER,
            quality_score FLOAT, created_at DATETIME, approved_at DATETIME
        )
    """)
    cur.execute("""
        CREATE TABLE scheduled_posts (
            id INTEGER PRIMARY KEY, reel_id INTEGER NOT NULL UNIQUE REFERENCES generated_reels(id), scheduled_time DATETIME NOT NULL,
            status VARCHAR(50) DEFAULT 'pending', retry_count INTEGER DEFAULT 0, error_message TEXT,
            created_at DATETIME, published_at DATETIME
        )
    """)
    cur.execute("INSERT INTO generated_reels (id, video_id, music_id, output_path) VALUES (1, 1, 1, 'existing_user_reel.mp4')")
    cur.execute(
        "INSERT INTO scheduled_posts (id, reel_id, scheduled_time, status, retry_count) "
        "VALUES (1, 1, '2026-09-11 18:00:00', 'pending', 0)"
    )
    conn.commit()
    conn.close()


class TestNonDestructiveMigration:
    def test_upgrades_existing_database_without_losing_data(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            _create_pre_issue_2_schema(path)

            engine = init_db(database_url=f"sqlite:///{path}")

            inspector = inspect(engine)
            columns = {c["name"] for c in inspector.get_columns("scheduled_posts")}
            for expected in ("last_attempt_at", "next_attempt_at", "claimed_at", "retry_count", "error_message"):
                assert expected in columns

            with engine.connect() as conn:
                row = conn.execute(
                    text("SELECT id, reel_id, status, retry_count FROM scheduled_posts WHERE id = 1")
                ).fetchone()
            assert row == (1, 1, "pending", 0)

            with engine.connect() as conn:
                reel_row = conn.execute(
                    text("SELECT output_path FROM generated_reels WHERE id = 1")
                ).fetchone()
            assert reel_row[0] == "existing_user_reel.mp4"
        finally:
            os.remove(path)

    def test_migration_is_idempotent(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            _create_pre_issue_2_schema(path)

            init_db(database_url=f"sqlite:///{path}")
            # Running it again must not raise or duplicate/alter anything.
            engine = init_db(database_url=f"sqlite:///{path}")

            with engine.connect() as conn:
                count = conn.execute(text("SELECT COUNT(*) FROM scheduled_posts")).fetchone()[0]
            assert count == 1
        finally:
            os.remove(path)

    def test_fresh_database_gets_full_schema_and_stamps_head(self):
        fd, path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.remove(path)  # init_db must create it from scratch
        try:
            engine = init_db(database_url=f"sqlite:///{path}")
            columns = {c["name"] for c in inspect(engine).get_columns("scheduled_posts")}
            assert {"last_attempt_at", "next_attempt_at", "claimed_at"}.issubset(columns)

            with engine.connect() as conn:
                heads = conn.execute(text("SELECT version_num FROM alembic_version")).fetchall()
            assert len(heads) == 1
        finally:
            if os.path.exists(path):
                os.remove(path)


def _create_0002_schema(path):
    _create_pre_issue_2_schema(str(path))
    with sqlite3.connect(path) as conn:
        for column in ('claimed_at', 'last_attempt_at', 'next_attempt_at'):
            conn.execute(f'ALTER TABLE scheduled_posts ADD COLUMN {column} DATETIME')
        for table in ('videos', 'music', 'quotes'):
            conn.execute(f'CREATE TABLE {table} (id INTEGER PRIMARY KEY)')
            conn.execute(f'INSERT INTO {table} VALUES (1)')


def _run_alembic(path, action, revision):
    from alembic import command
    from sqlalchemy import create_engine
    from src.database.migrations import _alembic_config

    engine = create_engine(f'sqlite:///{path}')
    try:
        with engine.connect() as connection:
            cfg = _alembic_config()
            cfg.attributes['connection'] = connection
            getattr(command, action)(cfg, revision)
    finally:
        engine.dispose()


def _assert_schema_and_rows(path, upgraded, reel_count=1):
    # Reopen the file to check committed DDL and data, independently of Alembic.
    from sqlalchemy import create_engine
    engine = create_engine(f'sqlite:///{path}')
    try:
        with engine.connect() as conn:
            for table in ('generated_reels', 'scheduled_posts', 'videos', 'music', 'quotes'):
                expected = reel_count if table == 'generated_reels' else 1
                assert conn.execute(text(f'SELECT COUNT(*) FROM {table}')).scalar_one() == expected
            columns = {row[1]: row for row in conn.execute(text('PRAGMA table_info(generated_reels)'))}
            assert ('content_plan_id' in columns) == upgraded
            assert ('content_plan_json' in columns) == upgraded
            for name in ('video_id', 'music_id'):
                assert columns[name][3] == (0 if upgraded else 1)
            if upgraded:
                assert columns['content_plan_id'][2] == 'VARCHAR(128)'
                assert columns['content_plan_json'][2] == 'TEXT'
                assert columns['content_plan_id'][3] == columns['content_plan_json'][3] == 0
            assert conn.execute(text('SELECT output_path FROM generated_reels WHERE id=1')).scalar_one() == 'existing_user_reel.mp4'
    finally:
        engine.dispose()


def test_0003_upgrade_downgrade_preserves_rows(tmp_path):
    path = tmp_path / 'legacy.db'
    _create_0002_schema(path)
    _run_alembic(path, 'stamp', '0002')
    for action, revision, upgraded in [('upgrade', 'head', True), ('downgrade', '-1', False), ('upgrade', 'head', True)]:
        _run_alembic(path, action, revision)
        _assert_schema_and_rows(path, upgraded)


def test_unstamped_0002_applies_0003_ddl(tmp_path):
    from sqlalchemy import create_engine
    from src.database.migrations import run_migrations

    path = tmp_path / 'unstamped.db'
    _create_0002_schema(path)
    engine = create_engine(f'sqlite:///{path}')
    try:
        run_migrations(engine)
        run_migrations(engine)
        with engine.connect() as conn:
            assert conn.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == '0003'
    finally:
        engine.dispose()
    _assert_schema_and_rows(path, True)


def test_0003_downgrade_refuses_null_fk_reels(tmp_path):
    import pytest

    path = tmp_path / 'plans.db'
    _create_0002_schema(path)
    _run_alembic(path, 'stamp', '0002')
    _run_alembic(path, 'upgrade', 'head')
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO generated_reels (id, output_path, content_plan_id) VALUES (2, 'plan.mp4', 'plan-2')")
    with pytest.raises(RuntimeError, match='ContentPlan reels exist; no rows are deleted'):
        _run_alembic(path, 'downgrade', '-1')
    _assert_schema_and_rows(path, True, reel_count=2)
    with sqlite3.connect(path) as conn:
        assert conn.execute('SELECT version_num FROM alembic_version').fetchone()[0] == '0003'
