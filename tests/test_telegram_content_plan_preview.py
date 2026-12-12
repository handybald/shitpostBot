"""All reel preview entry points support ContentPlan-only reels."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.controllers.telegram_bot import TelegramBot
from src.database.models import GeneratedReel
from tests.unit.test_content_plan import _make_plan
import json


@pytest.fixture
def preview_bot(monkeypatch, make_session):
    bot = TelegramBot.__new__(TelegramBot)
    bot.admin_users = [111]
    bot.orchestrator = None
    monkeypatch.setattr('src.controllers.telegram_bot.get_session', make_session)
    return bot


@pytest.mark.asyncio
@pytest.mark.parametrize('handler,exists', [
    ('queue', True), ('preview', True), ('schedulepreview', True),
    ('button_preview', False), ('button_preview', True),
])
async def test_null_fk_plan_preview(preview_bot, db_session, tmp_path, handler, exists):
    path = tmp_path / 'reel.mp4'
    if exists:
        path.write_bytes(b'fake video')
    plan = _make_plan(hook='A surprising hook')
    reel = GeneratedReel(output_path=str(path), content_plan_id=plan['plan_id'],
                         content_plan_json=json.dumps(plan), quality_score=None,
                         caption='caption', status='pending')
    db_session.add(reel)
    db_session.commit()
    message = SimpleNamespace(reply_text=AsyncMock(), reply_video=AsyncMock())
    query = SimpleNamespace(data=f'preview_{reel.id}', answer=AsyncMock(),
                            edit_message_text=AsyncMock(), edit_message_caption=AsyncMock(),
                            edit_message_media=AsyncMock())
    update = SimpleNamespace(effective_user=SimpleNamespace(id=111), message=message,
                             callback_query=query)
    await getattr(preview_bot, handler)(update, SimpleNamespace(args=[str(reel.id)]))
    if handler == 'queue':
        output = message.reply_text.call_args.args[0]
    elif handler == 'button_preview':
        if exists:
            query.edit_message_media.assert_awaited_once()
            output = query.edit_message_caption.call_args.kwargs['caption']
        else:
            output = query.edit_message_text.call_args.args[0]
    else:
        message.reply_video.assert_awaited_once()
        output = message.reply_video.call_args.kwargs['caption']
    assert plan['plan_id'] in output and plan['hook'] in output
    assert 'Scenes: 2' in output and '12.0s' in output and 'en' in output
    assert 'Quality: N/A' in output


def test_legacy_and_partial_reels_keep_content_lines(preview_bot, make_reel):
    reel = make_reel()
    output = preview_bot._reel_content_lines(reel, 40)
    assert f'Video: `{reel.video.filename}`' in output
    assert f'Music: `{reel.music.filename}`' in output
    assert 'Quote: N/A' in output
    reel.quote = None
    reel.music = None
    assert 'Music: `N/A`' in preview_bot._reel_content_lines(reel, None)
    assert preview_bot._fmt_quality(0.9) == '0.90'


@pytest.mark.parametrize('payload', [None, '{broken', 'null', '[]', '{"scenes":null}'])
def test_unavailable_or_malformed_plan(preview_bot, payload):
    reel = SimpleNamespace(video=None, music=None, quote=None,
                           content_plan_id=None, content_plan_json=payload)
    assert preview_bot._reel_content_lines(reel, 40) == 'Content details unavailable'
