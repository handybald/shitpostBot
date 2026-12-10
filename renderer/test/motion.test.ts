import assert from 'node:assert/strict';
import test from 'node:test';
import {gradeFilter} from '../src/lib/grades';
import {motionTransform} from '../src/lib/motion';
import {
  COLOR_GRADES,
  HEIGHT,
  MOTION_PRESETS,
  WIDTH,
} from '../src/lib/timeline';

const PROGRESS_SAMPLES = [0, 0.25, 0.5, 0.75, 1];
const FLOAT_EPS = 1e-9;

test('motionTransform satisfies no-exposed-edge invariant for all 6 presets across progress samples', () => {
  for (const preset of MOTION_PRESETS) {
    for (const progress of [...PROGRESS_SAMPLES, -0.5, 1.5]) {
      for (const seed of [0, 1, 2, 42]) {
        const {scale, translateX, translateY} = motionTransform(
          preset,
          progress,
          seed,
        );
        assert.ok(
          scale >= 1,
          `${preset} at progress=${progress} produced scale=${scale} < 1`,
        );
        const maxX = ((scale - 1) * WIDTH) / 2;
        const maxY = ((scale - 1) * HEIGHT) / 2;
        assert.ok(
          Math.abs(translateX) <= maxX + FLOAT_EPS,
          `${preset} at progress=${progress} seed=${seed} exceeded X bound: |${translateX}| > ${maxX}`,
        );
        assert.ok(
          Math.abs(translateY) <= maxY + FLOAT_EPS,
          `${preset} at progress=${progress} seed=${seed} exceeded Y bound: |${translateY}| > ${maxY}`,
        );
      }
    }
  }
});

test('static preset is the identity transform', () => {
  for (const progress of PROGRESS_SAMPLES) {
    assert.deepEqual(motionTransform('static', progress, 123), {
      scale: 1,
      translateX: 0,
      translateY: 0,
    });
  }
});

test('push_in, pull_out, pan_left, and pan_right move in expected directions', () => {
  assert.equal(motionTransform('push_in', 0, 1).scale, 1.0);
  assert.equal(motionTransform('push_in', 1, 1).scale, 1.15);

  assert.equal(motionTransform('pull_out', 0, 1).scale, 1.15);
  assert.equal(motionTransform('pull_out', 1, 1).scale, 1.0);

  const panLeftStart = motionTransform('pan_left', 0, 1);
  const panLeftEnd = motionTransform('pan_left', 1, 1);
  assert.equal(panLeftStart.scale, 1.12);
  assert.ok(panLeftStart.translateX > 0 && panLeftEnd.translateX < 0);

  const panRightStart = motionTransform('pan_right', 0, 1);
  const panRightEnd = motionTransform('pan_right', 1, 1);
  assert.equal(panRightStart.scale, 1.12);
  assert.ok(panRightStart.translateX < 0 && panRightEnd.translateX > 0);
});

test('parallax is deterministic for the same seed and differs between seeds 1 and 2', () => {
  const firstRun = motionTransform('parallax', 0.75, 1);
  const secondRun = motionTransform('parallax', 0.75, 1);
  assert.deepEqual(firstRun, secondRun);

  const seed1 = motionTransform('parallax', 0.75, 1);
  const seed2 = motionTransform('parallax', 0.75, 2);
  assert.notDeepEqual(seed1, seed2);
});

test('gradeFilter returns a valid CSS filter string for every color grade', () => {
  assert.equal(gradeFilter('neutral'), 'none');
  assert.match(gradeFilter('monochrome'), /grayscale\(1\)/);

  for (const grade of COLOR_GRADES) {
    const filter = gradeFilter(grade);
    assert.equal(typeof filter, 'string');
    assert.ok(filter.length > 0, `empty filter for grade ${grade}`);
  }
});
