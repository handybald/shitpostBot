"""Local plan orchestration without Gemini, asset generation or render binaries."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from src.assets.protocol import AssetError, ResolvedAsset
from src.content_plan import ContentPlan
from src.database.models import GeneratedReel
from src.rendering import RenderError, QualityGateError
from src.services.gemini_content_generator import ContentPlanGenerationError
from tests.helpers import make_orchestrator
from tests.unit.test_content_plan import _make_plan
import src.controllers.orchestrator as orchestrator_module


@pytest.fixture
def pipeline(monkeypatch, make_session, tmp_path):
    root = tmp_path / 'assets'
    (root / 'music').mkdir(parents=True)
    (root / 'music' / 'track.mp3').write_bytes(b'music')
    plan = ContentPlan.validate_with_asset_root(_make_plan(), root)
    assets = []
    for scene in plan.scenes:
        path = root / f'{scene.scene_id}.png'
        path.write_bytes(b'image')
        assets.append(ResolvedAsset(scene.scene_id, 'mflux', 'image', path, path.name))
    telegram = SimpleNamespace(send_reel_preview=AsyncMock(), send_notification=AsyncMock())
    orch = make_orchestrator(monkeypatch, make_session, telegram_bot=telegram,
                             config_data={'paths': {'asset_root': str(root)}})
    orch.session = make_session()
    orch.gemini_generator = SimpleNamespace(client=object(), generate_content_plan=Mock(return_value=plan))
    orch.asset_registry = SimpleNamespace(acquire_for_plan=Mock(return_value=assets))
    output = tmp_path / 'render.mp4'
    output.write_bytes(b'rendered video')
    renderer = Mock(return_value=SimpleNamespace(video_path=output))
    monkeypatch.setattr(orchestrator_module, 'render_plan', renderer)
    return orch, plan, renderer, root, output


@pytest.mark.asyncio
@pytest.mark.parametrize('method', ['generate_content', 'generate_two_part_content'])
async def test_plan_pipeline_persists_rendered_plan(pipeline, method):
    orch, plan, renderer, root, output = pipeline
    results = await getattr(orch, method)(count=1, theme='night')
    assert len(results) == 1
    reel = orch.session.query(GeneratedReel).one()
    assert reel.video_id is reel.music_id is reel.quote_id is None
    assert reel.content_plan_id == plan.plan_id
    rendered_plan = renderer.call_args.args[0]
    assert json.loads(reel.content_plan_json) == rendered_plan.model_dump(mode='json')
    assert [s.asset_path for s in rendered_plan.scenes] == ['scene-1.png', 'scene-2.png']
    assert rendered_plan.music_path == 'music/track.mp3'
    assert reel.output_path == output.as_posix() == results[0]['output_path']
    assert reel.caption == plan.caption and reel.duration == plan.duration_sec
    assert reel.file_size == output.stat().st_size
    assert reel.render_time >= 0 and reel.quality_score == 1.0 and reel.status == 'pending'
    orch.gemini_generator.generate_content_plan.assert_called_once_with(theme='night', asset_root=root)
    orch.telegram_bot.send_reel_preview.assert_awaited_once()
    preview = orch.telegram_bot.send_reel_preview.call_args.args[1]
    assert preview['content_plan_id'] == plan.plan_id and preview['quote'] == plan.hook
    assert preview['music_name'] == 'track.mp3' and preview['ai_generated'] is True
    if method == 'generate_two_part_content':
        assert results[0]['hook'] == plan.hook and results[0]['payoff'] is None


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', ['music', 'render', 'quality', 'assets', 'generation', 'unexpected'])
async def test_plan_failure_notifies_without_persisting(pipeline, failure):
    orch, plan, renderer, root, output = pipeline
    if failure == 'music':
        (root / 'music' / 'track.mp3').unlink()
    elif failure == 'render':
        renderer.side_effect = RenderError('render failed')
    elif failure == 'quality':
        renderer.side_effect = QualityGateError('gate failed', result=SimpleNamespace(passed=False))
    elif failure == 'assets':
        orch.asset_registry.acquire_for_plan.side_effect = AssetError('asset failed')
    elif failure == 'generation':
        orch.gemini_generator.generate_content_plan.side_effect = ContentPlanGenerationError('plan failed')
    else:
        renderer.side_effect = RuntimeError('unexpected failure')
    assert await orch.generate_content() == []
    assert orch.session.query(GeneratedReel).count() == 0
    orch.telegram_bot.send_reel_preview.assert_not_awaited()
    orch.telegram_bot.send_notification.assert_awaited_once()
    assert orch.telegram_bot.send_notification.call_args.kwargs['level'] == 'error'


def test_music_selection_is_sorted_seeded_and_audio_only(pipeline):
    orch, plan, _, root, _ = pipeline
    (root / 'music' / 'a.WAV').write_bytes(b'audio')
    (root / 'music' / 'ignored.txt').write_text('not audio')
    (root / 'music' / 'directory.mp3').mkdir()
    assert orch._select_music_track(plan.model_copy(update={'seed': 0})) == 'music/a.WAV'
    assert orch._select_music_track(plan.model_copy(update={'seed': 1})) == 'music/track.mp3'


@pytest.mark.asyncio
async def test_preview_failure_keeps_successful_reel(pipeline):
    orch, _, _, _, _ = pipeline
    orch.telegram_bot.send_reel_preview.side_effect = RuntimeError('Telegram unavailable')
    assert len(await orch.generate_content()) == 1
    assert orch.session.query(GeneratedReel).count() == 1
    orch.telegram_bot.send_notification.assert_awaited_once()
