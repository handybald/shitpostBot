"""Non-destructive schema migration runner (Alembic wrapper).

Fresh schemas are stamped at head. Unstamped existing schemas are detected
as 0001 (no claimed_at), 0002 (no content_plan_id), or 0003, then always
upgraded to head. Already tracked databases also always upgrade to head.
SQLite batch migrations may rebuild tables while preserving existing rows.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from src.utils.logger import get_logger

logger = get_logger(__name__)

ALEMBIC_INI_PATH = Path(__file__).resolve().parent.parent.parent / "alembic.ini"


def _alembic_config() -> Config:
    return Config(str(ALEMBIC_INI_PATH))


def _stamp(engine: Engine, revision: str) -> None:
    with engine.connect() as connection:
        cfg = _alembic_config()
        cfg.attributes["connection"] = connection
        command.stamp(cfg, revision)


def _upgrade_to_head(engine: Engine) -> None:
    with engine.connect() as connection:
        cfg = _alembic_config()
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")


def _detect_unstamped_revision(inspector) -> str:
    columns = {c["name"] for c in inspector.get_columns("scheduled_posts")}
    if "claimed_at" not in columns:
        return "0001"
    if "generated_reels" not in inspector.get_table_names():
        return "0002"
    reel_columns = {c["name"] for c in inspector.get_columns("generated_reels")}
    return "0003" if "content_plan_id" in reel_columns else "0002"


def run_migrations(engine: Engine) -> None:
    """Bring `engine`'s database up to date with the current models.

    Must be called after `Base.metadata.create_all(engine)`. Safe to call
    repeatedly (idempotent) and never destroys existing data.
    """
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())

    with engine.connect() as connection:
        current_heads = set(MigrationContext.configure(connection).get_current_heads())

    if current_heads:
        logger.debug(f"Database already tracked by Alembic at {current_heads}; upgrading to head")
        _upgrade_to_head(engine)
        return

    if "scheduled_posts" not in table_names:
        # Brand new database - create_all() already built the full current
        # schema (new columns included). Nothing to migrate, just stamp it.
        logger.info("Fresh database detected; stamping Alembic head (no migration needed)")
        _stamp(engine, "head")
        return

    revision = _detect_unstamped_revision(inspector)
    logger.info(f"Unstamped database detected at {revision}; upgrading to head")
    _stamp(engine, revision)
    _upgrade_to_head(engine)
    logger.info("Database migrated to head successfully; existing data preserved")
