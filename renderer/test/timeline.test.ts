import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import {
  FADE_FRAMES,
  FLASH_FRAMES,
  FPS,
  MUSIC_BASE_VOLUME,
  assetKind,
  flashOpacity,
  musicVolume,
  parseReelProps,
  planFrameCount,
  sceneFrameRanges,
  secToFrame,
  transitionInOpacity,
  type ContentPlan,
  type ReelProps,
} from '../src/lib/timeline';

const fixturePropsRaw = JSON.parse(
  fs.readFileSync(new URL('../fixtures/props.json', import.meta.url), 'utf8'),
) as Record<string, unknown>;

const fixturePlanRaw = JSON.parse(
  fs.readFileSync(new URL('../fixtures/plan.json', import.meta.url), 'utf8'),
) as Record<string, unknown>;

function cloneFixtureProps(): Record<string, unknown> {
  return structuredClone(fixturePropsRaw);
}

test('planFrameCount returns exact integer frames for 10.0 s and 15.0 s', () => {
  assert.equal(secToFrame(10.0), 300);
  assert.equal(planFrameCount({duration_sec: 10.0}), 300);
  assert.equal(planFrameCount({duration_sec: 15.0}), 450);
  assert.equal(FPS, 30);
});

test('sceneFrameRanges is contiguous, starts at 0, ends at planFrameCount, and absorbs <= 1/30 s gaps', () => {
  const plan: Pick<ContentPlan, 'duration_sec' | 'scenes'> = {
    duration_sec: 10.0,
    scenes: [
      {
        scene_id: 's1',
        start_sec: 0.0,
        end_sec: 3.3333,
        duration_sec: 3.3333,
        visual_prompt: 'p1',
        negative_prompt: '',
        asset_source: 'local',
        asset_path: 'still.jpg',
        motion_preset: 'push_in',
        transition: 'cut',
        color_grade: 'neutral',
        on_screen_text: null,
      },
      {
        scene_id: 's2',
        start_sec: 3.36, // 0.0267 s gap (<= 1/30 s)
        end_sec: 7.0,
        duration_sec: 3.64,
        visual_prompt: 'p2',
        negative_prompt: '',
        asset_source: 'local',
        asset_path: 'clip.mp4',
        motion_preset: 'pan_left',
        transition: 'fade',
        color_grade: 'warm_film',
        on_screen_text: null,
      },
      {
        scene_id: 's3',
        start_sec: 7.0,
        end_sec: 10.0,
        duration_sec: 3.0,
        visual_prompt: 'p3',
        negative_prompt: '',
        asset_source: 'local',
        asset_path: 'still.jpg',
        motion_preset: 'static',
        transition: 'flash',
        color_grade: 'monochrome',
        on_screen_text: null,
      },
    ],
  };

  const ranges = sceneFrameRanges(plan);
  assert.equal(ranges.length, 3);
  assert.equal(ranges[0].startFrame, 0);
  assert.equal(ranges[0].endFrame, 100);
  assert.equal(ranges[1].startFrame, 100);
  assert.equal(ranges[1].endFrame, 210);
  assert.equal(ranges[2].startFrame, 210);
  assert.equal(ranges[2].endFrame, planFrameCount(plan));

  for (let i = 0; i < ranges.length; i += 1) {
    assert.ok(ranges[i].endFrame - ranges[i].startFrame >= 1);
    if (i > 0) {
      assert.equal(ranges[i].startFrame, ranges[i - 1].endFrame);
    }
  }
});

test('parseReelProps accepts checked-in fixture and matches fixtures/plan.json', () => {
  const parsed: ReelProps = parseReelProps(fixturePropsRaw);
  assert.equal(parsed.plan.plan_id, 'smoke-fixture-001');
  assert.equal(parsed.plan.scenes.length, 3);
  assert.deepEqual(fixturePropsRaw.plan, fixturePlanRaw);
});

test('parseReelProps rejects invalid plans, paths, and enums', () => {
  // fps 25
  {
    const bad = cloneFixtureProps();
    (bad.plan as Record<string, unknown>).fps = 25;
    assert.throws(() => parseReelProps(bad), /fps/);
  }

  // 1 scene
  {
    const bad = cloneFixtureProps();
    const plan = bad.plan as Record<string, unknown>;
    const scenes = plan.scenes as Array<Record<string, unknown>>;
    scenes.splice(1);
    scenes[0].end_sec = 10.0;
    scenes[0].duration_sec = 10.0;
    assert.throws(() => parseReelProps(bad), /between 2 and 4/);
  }

  // 5 scenes
  {
    const bad = cloneFixtureProps();
    const plan = bad.plan as Record<string, unknown>;
    const baseScene = (plan.scenes as Array<Record<string, unknown>>)[0];
    plan.scenes = [0, 2, 4, 6, 8].map((start, idx) => ({
      ...baseScene,
      scene_id: `s-${idx + 1}`,
      start_sec: start,
      end_sec: start + 2,
      duration_sec: 2,
    }));
    assert.throws(() => parseReelProps(bad), /between 2 and 4/);
  }

  // overlap
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[1].start_sec = 3.5;
    scenes[1].duration_sec = 3.5;
    assert.throws(() => parseReelProps(bad), /overlap/i);
  }

  // gap of 0.1 s (> 1/30 s)
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].end_sec = 3.9;
    scenes[0].duration_sec = 3.9;
    assert.throws(() => parseReelProps(bad), /Gap between scenes/);
  }

  // null asset_path
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].asset_path = null;
    assert.throws(() => parseReelProps(bad), /asset_path/);
  }

  // absolute path
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].asset_path = '/abs/path.png';
    assert.throws(() => parseReelProps(bad), /relative path/i);
  }

  // parent traversal
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].asset_path = '../x.png';
    assert.throws(() => parseReelProps(bad), /\.\./);
  }

  // https URL
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].asset_path = 'https://example.com/image.png';
    assert.throws(() => parseReelProps(bad), /URL/);
  }

  // unknown motion preset
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].motion_preset = 'spin_wildly';
    assert.throws(() => parseReelProps(bad), /motion_preset/);
  }

  // non-zero first scene start
  {
    const bad = cloneFixtureProps();
    const scenes = (bad.plan as Record<string, unknown>).scenes as Array<
      Record<string, unknown>
    >;
    scenes[0].start_sec = 0.5;
    scenes[0].duration_sec = 3.5;
    assert.throws(() => parseReelProps(bad), /First scene must start at 0\.0/);
  }

  // traversal in voiceover_audio_path
  {
    const bad = cloneFixtureProps();
    (bad.plan as Record<string, unknown>).voiceover_audio_path = '../secret.m4a';
    assert.throws(() => parseReelProps(bad), /\.\./);
  }
});

test('assetKind classifies image and video extensions case-insensitively and rejects others', () => {
  assert.equal(assetKind('still.png'), 'image');
  assert.equal(assetKind('nested/photo.JPG'), 'image');
  assert.equal(assetKind('frame.jpeg'), 'image');
  assert.equal(assetKind('art.WEBP'), 'image');

  assert.equal(assetKind('clip.mp4'), 'video');
  assert.equal(assetKind('clips/take.MOV'), 'video');
  assert.equal(assetKind('reel.m4v'), 'video');
  assert.equal(assetKind('loop.webm'), 'video');

  assert.throws(() => assetKind('anim.gif'), /Unsupported asset extension/);
  assert.throws(() => assetKind('no_extension'), /Unsupported asset extension/);
});

test('transitionInOpacity ramps linearly on fade and stays 1 for cut, flash, and first scene', () => {
  assert.equal(transitionInOpacity('fade', 0, true), 1);
  assert.equal(transitionInOpacity('cut', 0, false), 1);
  assert.equal(transitionInOpacity('flash', 0, false), 1);

  assert.equal(transitionInOpacity('fade', 0, false), 0);
  assert.equal(transitionInOpacity('fade', 3, false), 3 / FADE_FRAMES);
  assert.equal(transitionInOpacity('fade', FADE_FRAMES, false), 1);
  assert.equal(transitionInOpacity('fade', FADE_FRAMES + 5, false), 1);
});

test('flashOpacity peaks at 1 on flash boundary, decays linearly over FLASH_FRAMES, and is 0 elsewhere', () => {
  const ranges = [
    {sceneId: 's1', startFrame: 0, endFrame: 120},
    {sceneId: 's2', startFrame: 120, endFrame: 210},
    {sceneId: 's3', startFrame: 210, endFrame: 300},
  ];
  const transitions = ['cut', 'fade', 'flash'] as const;

  assert.equal(flashOpacity(0, ranges, transitions), 0);
  assert.equal(flashOpacity(120, ranges, transitions), 0);
  assert.equal(flashOpacity(209, ranges, transitions), 0);
  assert.equal(flashOpacity(210, ranges, transitions), 1);
  assert.equal(flashOpacity(210 + FLASH_FRAMES / 2, ranges, transitions), 0.5);
  assert.equal(flashOpacity(210 + FLASH_FRAMES - 1, ranges, transitions), 1 / FLASH_FRAMES);
  assert.equal(flashOpacity(210 + FLASH_FRAMES, ranges, transitions), 0);
});

test('musicVolume fades in and out around MUSIC_BASE_VOLUME', () => {
  const totalFrames = 300;
  assert.equal(musicVolume(0, totalFrames), 0);
  assert.equal(musicVolume(15, totalFrames), MUSIC_BASE_VOLUME * 0.5);
  assert.equal(musicVolume(30, totalFrames), MUSIC_BASE_VOLUME);
  assert.equal(musicVolume(150, totalFrames), MUSIC_BASE_VOLUME);
  assert.equal(musicVolume(totalFrames - 31, totalFrames), MUSIC_BASE_VOLUME);
  assert.equal(musicVolume(totalFrames - 1, totalFrames), 0);
  assert.equal(musicVolume(-1, totalFrames), 0);
  assert.equal(musicVolume(totalFrames, totalFrames), 0);
});
