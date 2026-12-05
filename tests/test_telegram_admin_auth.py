import logging
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Keep controller imports from creating runtime log files during tests.
with patch("src.utils.logger.get_logger", side_effect=logging.getLogger):
    from src.controllers import telegram_bot
from src.utils.config_loader import Config
from src.database import init_db


def make_bot(monkeypatch, admin_users):
    config = {"telegram": {"bot_token": "test-token"}}
    if admin_users is not None:
        config["telegram"]["admin_users"] = admin_users
    monkeypatch.setattr(telegram_bot, "get_config_instance", lambda: Config(config))
    return telegram_bot.TelegramBot()


def test_zero_does_not_authorize_anyone(monkeypatch):
    bot = make_bot(monkeypatch, [0])
    assert bot.admin_users == []
    for user_id in (12345, 999, 0):
        assert bot._is_admin(user_id) is False


def test_only_allowlisted_user_is_authorized(monkeypatch):
    bot = make_bot(monkeypatch, [12345])
    assert bot._is_admin(12345) is True
    assert bot._is_admin(54321) is False
    assert bot._is_admin(0) is False


@pytest.mark.parametrize("raw", [
    [], None, ["${TELEGRAM_ADMIN_ID}"], ["your_telegram_user_id_here"],
    [-5], [True], [False], [None], ["0"], ["-5"], [1.5], ["²"],
    {}, {12345}, 1.5,
])
def test_invalid_configuration_authorizes_nobody(monkeypatch, raw):
    bot = make_bot(monkeypatch, raw)
    assert bot.admin_users == []
    assert bot._is_admin(12345) is False


@pytest.mark.parametrize("raw, expected", [
    (["12345"], [12345]),
    (12345, [12345]),
    ("12345", [12345]),
    ((12345, "54321"), [12345, 54321]),
    ([0, 12345], [12345]),
    ([" 12345 ", 54321, 12345, "54321", False, -5, None], [12345, 54321]),
])
def test_normalization_preserves_valid_ids(monkeypatch, raw, expected):
    bot = make_bot(monkeypatch, raw)
    assert bot.admin_users == expected
    for user_id in expected:
        assert bot._is_admin(user_id) is True
    assert bot._is_admin(0) is False
    assert bot._is_admin(999) is False


@pytest.mark.parametrize("user_id", [True, False, 1.0, "1", None])
def test_non_integer_user_ids_are_rejected(monkeypatch, user_id):
    bot = make_bot(monkeypatch, [1])
    assert bot._is_admin(user_id) is False


@pytest.mark.parametrize("raw, warns", [([0], True), ([12345], False)])
def test_startup_warning(monkeypatch, caplog, raw, warns):
    with caplog.at_level(logging.WARNING, logger="src.controllers.telegram_bot"):
        make_bot(monkeypatch, raw)
    warnings = [
        record for record in caplog.records
        if record.name == "src.controllers.telegram_bot" and record.levelno == logging.WARNING
    ]
    assert bool(warnings) is warns
    if warns:
        assert "admin" in warnings[0].getMessage()
        assert "Telegram control is disabled" in warnings[0].getMessage()
        assert "test-token" not in warnings[0].getMessage()


@pytest.mark.parametrize("raw, warns", [([0], True), ([12345], False)])
def test_startup_warning_after_migrations(monkeypatch, caplog, raw, warns):
    """Follow startup order: import controller, migrate, then construct bot."""
    engine = init_db(database_url="sqlite:///:memory:")
    try:
        assert telegram_bot.logger.disabled is False
        # fileConfig replaces root handlers; restore only pytest's capture handler.
        root = logging.getLogger()
        monkeypatch.setattr(root, "handlers", [*root.handlers, caplog.handler])
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="src.controllers.telegram_bot"):
            bot = make_bot(monkeypatch, raw)
        warnings = [
            record for record in caplog.records
            if record.name == "src.controllers.telegram_bot"
            and record.levelno == logging.WARNING
        ]
        assert bool(warnings) is warns
        if warns:
            assert "Telegram control is disabled" in warnings[0].getMessage()
        assert bot._is_admin(12345) is (not warns)
        assert bot._is_admin(999) is False
    finally:
        engine.dispose()
