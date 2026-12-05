"""Authorization regression tests for Telegram inline buttons."""

from datetime import datetime

import pytest

from src.controllers.telegram_bot import TelegramBot
from src.database.models import GeneratedReel, ScheduledPost


class FakeQuery:
    def __init__(self, data):
        self.data = data
        self.answers = []
        self.edits = []
        self.message = None

    async def answer(self, text=None, show_alert=False):
        self.answers.append(text)

    async def edit_message_caption(self, **kwargs):
        self.edits.append(("caption", kwargs))

    async def edit_message_text(self, *args, **kwargs):
        self.edits.append(("text", args, kwargs))

    async def edit_message_media(self, **kwargs):
        self.edits.append(("media", kwargs))


class FakeUser:
    def __init__(self, user_id):
        self.id = user_id


class FakeUpdate:
    def __init__(self, user_id, data):
        self.effective_user = FakeUser(user_id)
        self.callback_query = FakeQuery(data)
        self.message = None


class FakeOrchestrator:
    def __init__(self):
        self.calls = []

    async def schedule_reel(self, reel_id):
        self.calls.append(reel_id)
        return True, "scheduled"


@pytest.fixture()
def bot(monkeypatch, make_session):
    bot = TelegramBot.__new__(TelegramBot)
    bot.admin_users = [111]
    bot.orchestrator = FakeOrchestrator()
    bot.config = None
    monkeypatch.setattr("src.controllers.telegram_bot.get_session", make_session)
    return bot


@pytest.mark.asyncio
async def test_non_admin_approve_callback_changes_nothing(bot, make_reel, db_session, make_session):
    reel = make_reel()
    reel.status = "pending"
    db_session.commit()
    update = FakeUpdate(999, f"approve_{reel.id}")

    await bot.button_approve(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "pending"
        assert session.query(ScheduledPost).filter_by(reel_id=reel.id).count() == 0
    assert bot.orchestrator.calls == []
    assert "Unauthorized" in update.callback_query.answers[0]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
async def test_non_admin_reject_callback_keeps_reel_and_schedule(bot, make_reel, db_session, make_session):
    reel = make_reel()
    db_session.add(ScheduledPost(reel_id=reel.id, scheduled_time=datetime.utcnow(), status="pending"))
    db_session.commit()
    update = FakeUpdate(999, f"reject_{reel.id}")

    await bot.button_reject(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "approved"
        assert session.query(ScheduledPost).filter_by(reel_id=reel.id).count() == 1
    assert bot.orchestrator.calls == []
    assert "Unauthorized" in update.callback_query.answers[0]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
async def test_non_admin_preview_callback_is_refused(bot, make_reel):
    reel = make_reel()
    update = FakeUpdate(999, f"preview_{reel.id}")

    await bot.button_preview(update, context=None)

    assert "Unauthorized" in update.callback_query.answers[0]
    assert update.callback_query.edits == []
    assert bot.orchestrator.calls == []


@pytest.mark.asyncio
async def test_admin_approve_callback_approves_reel(bot, make_reel, db_session, make_session):
    reel = make_reel()
    reel.status = "pending"
    db_session.commit()
    update = FakeUpdate(111, f"approve_{reel.id}")

    await bot.button_approve(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "approved"
    assert bot.orchestrator.calls == [reel.id]
    assert update.callback_query.answers[0].startswith("✅")
