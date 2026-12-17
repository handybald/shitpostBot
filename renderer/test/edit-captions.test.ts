import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import {parseContentPlan, shouldUseSceneVideoAudio} from '../src/lib/timeline';
import {EDIT_FONT_STACK, SAFE_AREA, editHookBox, editPunchlineBox, safeAreaRect,
  splitHookIntoSteps, fitEditHook, buildEditCaptionTimeline, activeEditHookAt, activeEditPunchlineAt} from '../src/lib/captions';

function rawPlan() {
  const raw = JSON.parse(fs.readFileSync(new URL('../fixtures/plan.json', import.meta.url), 'utf8'));
  return {...raw, duration_sec: 10, caption_style: 'edit', hook: 'MOST MEN\nBRAKE HERE.',
    punchline_words: ['YOU', 'OPEN', 'THE', 'THROTTLE.'], music_path: null, voiceover_audio_path: null,
    scenes: [{...raw.scenes[0], start_sec: 0, end_sec: 10, duration_sec: 10, asset_path: 'single.mp4', asset_source: 'local'}]};
}

test('single-shot contract accepts edit style and rejects malformed words', () => {
  const plan = parseContentPlan(rawPlan());
  assert.equal(plan.caption_style, 'edit');
  for (const words of [[], ['x', 'x', 'x', 'x', 'x', 'x', 'x'], [' '], ['two words']]) {
    assert.throws(() => parseContentPlan({...rawPlan(), punchline_words: words}), /punchline_words/);
  }
  assert.throws(() => parseContentPlan({...rawPlan(), caption_style: 'wrong'}), /caption_style/);
  const legacy = rawPlan();
  delete legacy.caption_style;
  delete legacy.punchline_words;
  assert.equal(parseContentPlan(legacy).caption_style, 'default');
  assert.equal(parseContentPlan(legacy).punchline_words, null);
});

test('scene audio only for one video with neither music nor voiceover', () => {
  const plan = parseContentPlan(rawPlan());
  assert.equal(shouldUseSceneVideoAudio(plan), true);
  assert.equal(shouldUseSceneVideoAudio({...plan, music_path: 'music.wav'}), false);
  assert.equal(shouldUseSceneVideoAudio({...plan, voiceover_audio_path: 'voice.wav'}), false);
  assert.equal(shouldUseSceneVideoAudio({...plan, scenes: [plan.scenes[0], plan.scenes[0]]}), false);
  assert.equal(shouldUseSceneVideoAudio({...plan, scenes: [{...plan.scenes[0], asset_path: 'image.png'}]}), false);
});

test('edit captions use top safe area, build hook and hard-cut one word at a time', () => {
  const plan = parseContentPlan(rawPlan());
  assert.match(EDIT_FONT_STACK, /Impact/);
  assert.equal(editHookBox().y, SAFE_AREA.top);
  assert.ok(editHookBox().maxHeight <= safeAreaRect().height / 3);
  const punchBox = editPunchlineBox();
  assert.ok(Math.abs(punchBox.y + punchBox.maxHeight / 2 - (safeAreaRect().y + safeAreaRect().height / 2)) <= 1);
  assert.deepEqual(splitHookIntoSteps('MOST MEN BRAKE HERE.'), ['MOST MEN', 'MOST MEN\nBRAKE HERE.']);
  assert.deepEqual(splitHookIntoSteps('JUST GO'), ['JUST GO']);
  assert.equal(fitEditHook('MOST MEN\nBRAKE HERE.').text, 'MOST MEN\nBRAKE HERE.');
  const timeline = buildEditCaptionTimeline(plan);
  assert.equal(timeline.hookCues[0].startSec, 0.05);
  assert.ok(timeline.hookCues[0].startSec < 0.2);
  assert.equal(activeEditHookAt(timeline.hookCues, 0), null);
  assert.equal(activeEditHookAt(timeline.hookCues, 0.1)?.text, 'MOST MEN');
  assert.equal(activeEditHookAt(timeline.hookCues, 2)?.text, 'MOST MEN\nBRAKE HERE.');
  assert.equal(timeline.punchlineStartSec, 6.5);
  const cues = timeline.punchlineCues;
  cues.forEach((cue, i) => {
    assert.equal(activeEditPunchlineAt(cues, cue.startSec), cue);
    if (i > 0) assert.equal(cues[i - 1].endSec, cue.startSec);
    if (!cue.isLast) assert.ok(cue.fontSize < cues.at(-1)!.fontSize);
  });
  assert.equal(cues.at(-1)!.endSec, 10);
  assert.equal(activeEditHookAt(timeline.hookCues, 6.5), null);
  assert.equal(activeEditPunchlineAt(cues, 10), null);
});

test('long final words remain largest and fit safely without truncation', () => {
  const plan = parseContentPlan({...rawPlan(), punchline_words: ['GO', 'EXTRAORDINARILY']});
  const cues = buildEditCaptionTimeline(plan).punchlineCues;
  assert.ok(cues[1].fontSize > cues[0].fontSize);
  assert.ok(cues[1].fontSize * cues[1].word.length * editPunchlineBox().charWidthRatio < editPunchlineBox().maxWidth);
});
