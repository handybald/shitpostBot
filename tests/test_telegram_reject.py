"""Regression tests for cancelling ScheduledPost rows on reel rejection."""

from types import SimpleNamespace

import pytest
from telegram.error import BadRequest

from src.controllers.telegram_bot import TelegramBot
from src.database.models import GeneratedReel, ScheduledPost
from src.database.repositories import ScheduledPostRepository
from src.utils import datetime_helpers as dh


class FakeQuery:
    def __init__(self, data):
        self.data = data
        self.answers = []
        self.edits = []
        self.message = None

    async def answer(self, text=None, show_alert=False):
        self.answers.append((text, show_alert))

    async def edit_message_caption(self, **kwargs):
        self.edits.append(("caption", kwargs))

    async def edit_message_text(self, *args, **kwargs):
        self.edits.append(("text", args, kwargs))


class FakeMessage:
    def __init__(self):
        self.replies = []

    async def reply_text(self, text, **kwargs):
        self.replies.append((text, kwargs))


class FakeUser:
    def __init__(self, user_id):
        self.id = user_id


class FakeCallbackUpdate:
    def __init__(self, user_id, data):
        self.effective_user = FakeUser(user_id)
        self.callback_query = FakeQuery(data)
        self.message = None


class FakeCommandUpdate:
    def __init__(self, user_id):
        self.effective_user = FakeUser(user_id)
        self.message = FakeMessage()
        self.callback_query = None


@pytest.fixture()
def bot(monkeypatch, make_session):
    bot = TelegramBot.__new__(TelegramBot)
    bot.admin_users = [111]
    bot.orchestrator = None
    bot.config = None
    monkeypatch.setattr("src.controllers.telegram_bot.get_session", make_session)
    return bot


class TestScheduledPostCancel:
    def test_cancel_pending_sets_cancelled_and_excludes_from_scheduler(
        self, db_session, make_reel, fake_clock
    ):
        reel = make_reel()
        due = dh.utc_for_db(fake_clock.now())
        post = ScheduledPost(
            reel_id=reel.id,
            scheduled_time=due,
            status="pending",
            retry_count=0,
            error_message="prior note",
        )
        db_session.add(post)
        db_session.commit()

        repo = ScheduledPostRepository(db_session)
        assert repo.cancel(post.id) is True

        db_session.refresh(post)
        assert post.status == "cancelled"
        assert post.next_attempt_at is None
        assert post.scheduled_time == due
        assert post.retry_count == 0
        assert post.error_message == "prior note"
        assert repo.get_due_posts(now=due) == []
        assert repo.get_claimable(now=due) == []
        assert repo.force_claim_now(post.id) is False

    def test_cancel_retry_wait_clears_next_attempt_and_preserves_history(
        self, db_session, make_reel, fake_clock
    ):
        reel = make_reel()
        due = dh.utc_for_db(fake_clock.now())
        post = ScheduledPost(
            reel_id=reel.id,
            scheduled_time=due,
            status="retry_wait",
            retry_count=2,
            error_message="temporary API failure",
            last_attempt_at=due,
            next_attempt_at=due,
        )
        db_session.add(post)
        db_session.commit()

        repo = ScheduledPostRepository(db_session)
        assert repo.cancel(post.id) is True

        db_session.refresh(post)
        assert post.status == "cancelled"
        assert post.next_attempt_at is None
        assert post.retry_count == 2
        assert post.error_message == "temporary API failure"
        assert post.last_attempt_at == due
        assert post.scheduled_time == due
        assert repo.get_due_posts(now=due) == []
        assert repo.get_claimable(now=due) == []
        assert repo.force_claim_now(post.id) is False

    @pytest.mark.parametrize(
        "initial_status",
        ["publishing", "published", "failed", "cancelled"],
    )
    def test_cancel_returns_false_for_non_cancellable_statuses(
        self, db_session, make_reel, fake_clock, initial_status
    ):
        reel = make_reel()
        due = dh.utc_for_db(fake_clock.now())
        post = ScheduledPost(
            reel_id=reel.id,
            scheduled_time=due,
            status=initial_status,
            retry_count=1,
            next_attempt_at=due,
        )
        db_session.add(post)
        db_session.commit()

        repo = ScheduledPostRepository(db_session)
        assert repo.cancel(post.id) is False

        db_session.refresh(post)
        assert post.status == initial_status
        assert post.next_attempt_at == due
        assert post.retry_count == 1


@pytest.mark.asyncio
async def test_button_reject_pending_cancels_instead_of_deleting(
    bot, make_reel, db_session, make_session, fake_clock
):
    reel = make_reel()
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(reel_id=reel.id, scheduled_time=due, status="pending")
    db_session.add(post)
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == "cancelled"
        assert reloaded_post.next_attempt_at is None
        assert reloaded_reel.status == "rejected"

    assert len(update.callback_query.answers) == 1
    assert update.callback_query.answers[0][1] is True
    assert len(update.callback_query.edits) == 1


@pytest.mark.asyncio
async def test_button_reject_retry_wait_cancels_and_clears_next_attempt(
    bot, make_reel, db_session, make_session, fake_clock
):
    reel = make_reel()
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(
        reel_id=reel.id,
        scheduled_time=due,
        status="retry_wait",
        retry_count=2,
        next_attempt_at=due,
        error_message="transient error",
    )
    db_session.add(post)
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == "cancelled"
        assert reloaded_post.next_attempt_at is None
        assert reloaded_post.retry_count == 2
        assert reloaded_post.error_message == "transient error"
        assert reloaded_reel.status == "rejected"

    assert len(update.callback_query.answers) == 1
    assert update.callback_query.answers[0][1] is True
    assert len(update.callback_query.edits) == 1


@pytest.mark.asyncio
async def test_button_reject_publishing_refuses_without_modifying_rows(
    bot, make_reel, db_session, make_session, fake_clock
):
    reel = make_reel()
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(
        reel_id=reel.id,
        scheduled_time=due,
        status="publishing",
        claimed_at=due,
    )
    db_session.add(post)
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == "publishing"
        assert reloaded_reel.status == "approved"

    assert update.callback_query.answers == [
        (f"❌ Cannot reject reel #{reel.id}: scheduled post is currently publishing.", True)
    ]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
@pytest.mark.parametrize("reel_status", ["published", "approved"])
async def test_button_reject_published_refuses_without_modifying_rows(
    bot, make_reel, db_session, make_session, fake_clock, reel_status
):
    reel = make_reel()
    reel.status = reel_status
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(
        reel_id=reel.id,
        scheduled_time=due,
        status="published",
        published_at=due,
    )
    db_session.add(post)
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == "published"
        assert reloaded_reel.status == reel_status

    assert update.callback_query.answers == [
        (f"❌ Cannot reject reel #{reel.id}: post has already been published.", True)
    ]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
@pytest.mark.parametrize("terminal_status", ["failed", "cancelled"])
async def test_button_reject_terminal_failed_or_cancelled_preserves_row(
    bot, make_reel, db_session, make_session, fake_clock, terminal_status
):
    reel = make_reel()
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(
        reel_id=reel.id,
        scheduled_time=due,
        status=terminal_status,
        retry_count=5 if terminal_status == "failed" else 1,
        error_message="exhausted retries" if terminal_status == "failed" else None,
    )
    db_session.add(post)
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == terminal_status
        assert reloaded_reel.status == "rejected"

    assert len(update.callback_query.answers) == 1
    assert len(update.callback_query.edits) == 1


@pytest.mark.asyncio
async def test_button_reject_no_scheduled_post_marks_pending_reel_rejected(
    bot, make_reel, db_session, make_session
):
    reel = make_reel()
    reel.status = "pending"
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "rejected"
        assert session.query(ScheduledPost).filter_by(reel_id=reel.id).count() == 0

    assert len(update.callback_query.answers) == 1
    assert len(update.callback_query.edits) == 1


@pytest.mark.asyncio
async def test_button_reject_no_scheduled_post_refuses_published_reel(
    bot, make_reel, db_session, make_session
):
    reel = make_reel()
    reel.status = "published"
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "published"

    assert update.callback_query.answers == [
        (f"❌ Cannot reject reel #{reel.id}: post has already been published.", True)
    ]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
async def test_button_reject_race_with_claim_refuses(
    bot, monkeypatch, make_reel, db_session, make_session, fake_clock
):
    reel = make_reel()
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(reel_id=reel.id, scheduled_time=due, status="pending")
    db_session.add(post)
    db_session.commit()

    real_cancel = ScheduledPostRepository.cancel

    def racing_cancel(self_repo, post_id):
        with make_session() as worker_session:
            worker_repo = ScheduledPostRepository(worker_session)
            assert worker_repo.claim(post_id, expected_status="pending", now=due) is True
        return real_cancel(self_repo, post_id)

    monkeypatch.setattr(ScheduledPostRepository, "cancel", racing_cancel)

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")
    await bot.button_reject(update, context=None)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == "publishing"
        assert reloaded_reel.status == "approved"

    assert update.callback_query.answers == [
        (f"❌ Cannot reject reel #{reel.id}: scheduled post is currently publishing.", True)
    ]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
@pytest.mark.parametrize("initial_status", ["pending", "retry_wait"])
async def test_command_reject_cancels_pending_and_retry_wait(
    bot, make_reel, db_session, make_session, fake_clock, initial_status
):
    reel = make_reel()
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(
        reel_id=reel.id,
        scheduled_time=due,
        status=initial_status,
        next_attempt_at=due if initial_status == "retry_wait" else None,
    )
    db_session.add(post)
    db_session.commit()

    update = FakeCommandUpdate(111)
    context = SimpleNamespace(args=[str(reel.id)])
    await bot.reject(update, context)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == "cancelled"
        assert reloaded_post.next_attempt_at is None
        assert reloaded_reel.status == "rejected"

    assert len(update.message.replies) == 1
    assert f"Reel #{reel.id} rejected" in update.message.replies[0][0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "blocking_status, reel_status, expected_message",
    [
        ("publishing", "approved", "scheduled post is currently publishing."),
        ("published", "published", "post has already been published."),
        ("published", "approved", "post has already been published."),
    ],
)
async def test_command_reject_refuses_publishing_and_published(
    bot, make_reel, db_session, make_session, fake_clock,
    blocking_status, reel_status, expected_message,
):
    reel = make_reel()
    reel.status = reel_status
    due = dh.utc_for_db(fake_clock.now())
    post = ScheduledPost(
        reel_id=reel.id,
        scheduled_time=due,
        status=blocking_status,
    )
    db_session.add(post)
    db_session.commit()

    update = FakeCommandUpdate(111)
    context = SimpleNamespace(args=[str(reel.id)])
    await bot.reject(update, context)

    with make_session() as session:
        reloaded_post = session.get(ScheduledPost, post.id)
        reloaded_reel = session.get(GeneratedReel, reel.id)
        assert reloaded_post is not None
        assert reloaded_post.status == blocking_status
        assert reloaded_reel.status == reel_status

    assert len(update.message.replies) == 1
    assert update.message.replies[0][0] == f"❌ Cannot reject reel #{reel.id}: {expected_message}"


@pytest.mark.asyncio
async def test_button_reject_caption_edit_bad_request_falls_back_to_text_edit(
    bot, make_reel, db_session, make_session
):
    reel = make_reel()
    reel.status = "pending"
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")

    async def fail_caption(**kwargs):
        raise BadRequest("Message has no caption")

    update.callback_query.edit_message_caption = fail_caption

    await bot.button_reject(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "rejected"

    assert update.callback_query.answers == [("❌ Reel rejected and deleted", True)]
    assert len(update.callback_query.edits) == 1
    assert update.callback_query.edits[0][0] == "text"


@pytest.mark.asyncio
async def test_button_reject_both_edits_bad_request_completes_cleanly(
    bot, make_reel, db_session, make_session
):
    reel = make_reel()
    reel.status = "pending"
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")

    async def fail_caption(**kwargs):
        raise BadRequest("Message has no caption")

    async def fail_text(*args, **kwargs):
        raise BadRequest("Message is not modified")

    update.callback_query.edit_message_caption = fail_caption
    update.callback_query.edit_message_text = fail_text

    await bot.button_reject(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "rejected"

    assert update.callback_query.answers == [("❌ Reel rejected and deleted", True)]
    assert update.callback_query.edits == []


@pytest.mark.asyncio
async def test_button_reject_caption_edit_runtime_error_skips_text_fallback(
    bot, make_reel, db_session, make_session
):
    reel = make_reel()
    reel.status = "pending"
    db_session.commit()

    update = FakeCallbackUpdate(111, f"reject_{reel.id}")

    async def fail_caption(**kwargs):
        raise RuntimeError("unexpected edit failure")

    update.callback_query.edit_message_caption = fail_caption

    await bot.button_reject(update, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "rejected"

    assert update.callback_query.edits == []
    assert update.callback_query.answers == [
        ("❌ Reel rejected and deleted", True),
        ("Error: unexpected edit failure", True),
    ]


@pytest.mark.asyncio
async def test_approve_reel_caption_edit_bad_request_falls_back_to_text_edit(
    bot, make_reel, db_session, make_session
):
    reel = make_reel()
    reel.status = "pending"
    reel.approved_at = None
    db_session.commit()

    query = FakeQuery(f"approve_{reel.id}")

    async def fail_caption(**kwargs):
        raise BadRequest("Message has no caption")

    query.edit_message_caption = fail_caption

    await bot.approve_reel(query, reel.id, context=None)

    with make_session() as session:
        assert session.get(GeneratedReel, reel.id).status == "approved"

    assert len(query.answers) == 1
    assert len(query.edits) == 1
    assert query.edits[0][0] == "text"
