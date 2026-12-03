import logging

import pytest
import yaml

from src.utils.config_loader import Config, load_config, substitute_env_vars


def load_data(tmp_path, data):
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(data))
    return load_config(path)


@pytest.mark.parametrize("placeholder", ["${BOT_TEST_VALUE}", "${BOT_TEST_VALUE:default}"])
@pytest.mark.parametrize("value, expected", [("configured", "configured"), ("12345", 12345), ("", "")])
def test_set_variable(monkeypatch, tmp_path, placeholder, value, expected):
    monkeypatch.setenv("BOT_TEST_VALUE", value)
    assert load_data(tmp_path, {"value": placeholder}) == {"value": expected}


def test_unset_token_is_none(monkeypatch, tmp_path):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    data = load_data(tmp_path, {"telegram": {"bot_token": "${TELEGRAM_BOT_TOKEN}"}})
    assert data == {"telegram": {"bot_token": None}}
    assert Config(data).get("telegram.bot_token") is None


@pytest.mark.parametrize("default, expected", [("us-east-1", "us-east-1"), ("", ""), ("123", 123)])
def test_unset_variable_with_default(monkeypatch, tmp_path, default, expected, caplog):
    monkeypatch.delenv("AWS_REGION", raising=False)
    with caplog.at_level(logging.WARNING):
        assert load_data(tmp_path, {"region": "${AWS_REGION:" + default + "}"}) == {"region": expected}
    assert not caplog.records


def test_embedded_missing_variable_invalidates_whole_string(monkeypatch, tmp_path):
    monkeypatch.delenv("BOT_TEST_MISSING", raising=False)
    monkeypatch.setenv("BOT_TEST_SET", "configured")
    data = load_data(tmp_path, {"value": "${BOT_TEST_SET}-prefix-${BOT_TEST_MISSING}"})
    assert data["value"] is None


def test_unset_list_entries_are_dropped_but_nulls_preserved(monkeypatch, tmp_path):
    monkeypatch.delenv("TELEGRAM_ADMIN_ID", raising=False)
    data = load_data(tmp_path, {
        "admins": ["${TELEGRAM_ADMIN_ID}"],
        "mixed": [None, "prefix-${TELEGRAM_ADMIN_ID}", {"id": "${TELEGRAM_ADMIN_ID}"}, [None], "kept"],
    })
    assert data == {"admins": [], "mixed": [None, {"id": None}, [None], "kept"]}


def test_set_list_entry_is_converted_to_int(monkeypatch, tmp_path):
    monkeypatch.setenv("TELEGRAM_ADMIN_ID", "12345")
    assert load_data(tmp_path, {"admins": ["${TELEGRAM_ADMIN_ID}"]}) == {"admins": [12345]}


def test_missing_names_warn_once_per_load_without_values(monkeypatch, tmp_path, caplog):
    for name in ("BOT_TEST_A", "BOT_TEST_B"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("BOT_TEST_SET", "test-value-must-not-be-logged")
    data = {
        "first": "${BOT_TEST_B}-${BOT_TEST_A}-${BOT_TEST_B}",
        "nested": ["${BOT_TEST_A}", {"value": "${BOT_TEST_B}"}],
        "set": "${BOT_TEST_SET}",
    }
    with caplog.at_level(logging.WARNING):
        load_data(tmp_path, data)
        load_data(tmp_path, data)
    assert len(caplog.records) == 2
    for record in caplog.records:
        assert record.name == "src.utils.config_loader"
        assert record.levelno == logging.WARNING
        assert record.getMessage() == (
            "Config references unset environment variable(s) with no default: BOT_TEST_A, BOT_TEST_B"
        )


def test_plain_values_keep_existing_behavior(tmp_path):
    data = {"text": "plain", "number": 42, "float": 1.5, "bool": True, "null": None, "list": [None, "text"]}
    assert load_data(tmp_path, data) == data
    assert substitute_env_vars("123") == 123


def test_replacements_are_not_expanded_again(monkeypatch):
    monkeypatch.setenv("BOT_TEST_A", "${BOT_TEST_B}")
    monkeypatch.setenv("BOT_TEST_B", "resolved")
    assert substitute_env_vars("${BOT_TEST_A}-${BOT_TEST_B}") == "${BOT_TEST_B}-resolved"
