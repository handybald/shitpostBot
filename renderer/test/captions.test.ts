import assert from 'node:assert/strict';
import test from 'node:test';
import {
  SAFE_AREA,
  activeLineAt,
  captionTextBox,
  fitTextToBox,
  groupWordsIntoLines,
  onScreenTextBox,
  safeAreaRect,
  textRegionContainment,
} from '../src/lib/captions';
import {HEIGHT, WIDTH, type WordTiming} from '../src/lib/timeline';

test('groupWordsIntoLines splits at maxWordsPerLine and ignores empty/whitespace words', () => {
  const words: WordTiming[] = [
    {word: '   ', startSec: 0.0, endSec: 0.1},
    {word: 'one', startSec: 0.1, endSec: 0.3},
    {word: 'two', startSec: 0.3, endSec: 0.5},
    {word: '', startSec: 0.5, endSec: 0.6},
    {word: 'three', startSec: 0.6, endSec: 0.8},
    {word: 'four', startSec: 0.8, endSec: 1.0},
    {word: 'five', startSec: 1.0, endSec: 1.3},
  ];

  const lines = groupWordsIntoLines(words, 4);
  assert.equal(lines.length, 2);
  assert.equal(lines[0].text, 'one two three four');
  assert.equal(lines[0].startSec, 0.1);
  assert.equal(lines[0].endSec, 1.0);
  assert.equal(lines[1].text, 'five');
  assert.equal(lines[1].startSec, 1.0);
  assert.equal(lines[1].endSec, 1.3);
});

test('groupWordsIntoLines breaks early on sentence-ending punctuation', () => {
  const words: WordTiming[] = [
    {word: 'Wait.', startSec: 0.0, endSec: 0.4},
    {word: 'Did', startSec: 0.5, endSec: 0.7},
    {word: 'that', startSec: 0.7, endSec: 0.9},
    {word: 'work?', startSec: 0.9, endSec: 1.2},
    {word: 'Yes!', startSec: 1.3, endSec: 1.6},
    {word: 'Really', startSec: 1.7, endSec: 2.0},
  ];

  const lines = groupWordsIntoLines(words, 4);
  assert.deepEqual(
    lines.map((line) => line.text),
    ['Wait.', 'Did that work?', 'Yes!', 'Really'],
  );
});

test('activeLineAt respects line spans, holdSec, and non-overlapping transitions', () => {
  const lines = groupWordsIntoLines(
    [
      {word: 'First', startSec: 1.0, endSec: 1.5},
      {word: 'line.', startSec: 1.5, endSec: 2.0},
      {word: 'Second', startSec: 2.5, endSec: 3.0},
      {word: 'line.', startSec: 3.0, endSec: 3.5},
      {word: 'Touching.', startSec: 3.5, endSec: 4.0},
    ],
    4,
  );

  assert.equal(activeLineAt(lines, 0.5), null);
  assert.equal(activeLineAt(lines, 1.0)?.text, 'First line.');
  assert.equal(activeLineAt(lines, 2.1, 0.15)?.text, 'First line.');
  assert.equal(activeLineAt(lines, 2.2, 0.15), null);
  assert.equal(activeLineAt(lines, 2.5)?.text, 'Second line.');
  // At exact start of touching line, the next line takes over cleanly.
  assert.equal(activeLineAt(lines, 3.5, 0.15)?.text, 'Touching.');
  assert.equal(activeLineAt(lines, 4.15, 0.15)?.text, 'Touching.');
  assert.equal(activeLineAt(lines, 4.2, 0.15), null);
});

test('SAFE_AREA and safeAreaRect lie strictly inside 1080x1920', () => {
  assert.deepEqual(SAFE_AREA, {top: 220, bottom: 420, left: 60, right: 60});
  const rect = safeAreaRect();
  assert.equal(rect.x, 60);
  assert.equal(rect.y, 220);
  assert.equal(rect.width, WIDTH - 120);
  assert.equal(rect.height, HEIGHT - 640);
  assert.ok(rect.x >= 0 && rect.y >= 0);
  assert.ok(rect.width > 0 && rect.height > 0);
  assert.ok(rect.x + rect.width <= WIDTH);
  assert.ok(rect.y + rect.height <= HEIGHT);
});

test('onScreenTextBox and captionTextBox lie inside safeAreaRect without overlapping', () => {
  const safe = safeAreaRect();
  const topBox = onScreenTextBox(safe);
  const bottomBox = captionTextBox(safe);

  for (const box of [topBox, bottomBox]) {
    assert.ok(box.x >= safe.x);
    assert.ok(box.y >= safe.y);
    assert.ok(box.x + box.maxWidth <= safe.x + safe.width);
    assert.ok(box.y + box.maxHeight <= safe.y + safe.height);
    assert.ok(box.maxWidth - 2 * box.paddingX > 0);
    assert.ok(box.maxHeight - 2 * box.paddingY > 0);
  }
  assert.ok(topBox.y + topBox.maxHeight <= bottomBox.y);
});

test('fitTextToBox keeps maxFontSize for short text and scales down for medium text', () => {
  const topBox = onScreenTextBox();
  const shortLayout = fitTextToBox('First scene — push in', topBox);
  assert.equal(shortLayout.fontSize, topBox.maxFontSize);
  assert.equal(shortLayout.truncated, false);
  assert.ok(shortLayout.estimatedWidth <= topBox.maxWidth);
  assert.ok(shortLayout.estimatedHeight <= topBox.maxHeight);

  const mediumText = Array(25).fill('deterministic').join(' ');
  const mediumLayout = fitTextToBox(mediumText, topBox);
  assert.ok(mediumLayout.fontSize < topBox.maxFontSize);
  assert.ok(mediumLayout.fontSize >= topBox.minFontSize);
  assert.equal(mediumLayout.truncated, false);
  assert.ok(mediumLayout.lines.length <= mediumLayout.maxLines);
  assert.ok(mediumLayout.estimatedWidth <= topBox.maxWidth);
  assert.ok(mediumLayout.estimatedHeight <= topBox.maxHeight);

  const emptyLayout = fitTextToBox('   ', topBox);
  assert.equal(emptyLayout.text, '');
  assert.deepEqual(emptyLayout.lines, []);
  assert.equal(emptyLayout.truncated, false);
});

test('fitTextToBox enforces safe-area bounds for 500-word on_screen_text', () => {
  const safe = safeAreaRect();
  const topBox = onScreenTextBox(safe);
  const hugeText = Array(500).fill('oversized').join(' ');

  const layout = fitTextToBox(hugeText, topBox);
  assert.equal(layout.fontSize, topBox.minFontSize);
  assert.equal(layout.truncated, true);
  assert.ok(layout.lines.length >= 1);
  assert.ok(layout.lines.length <= layout.maxLines);
  for (const line of layout.lines) {
    assert.ok(Array.from(line).length <= layout.maxCharsPerLine);
  }
  assert.ok(layout.text.endsWith('…'));
  assert.ok(layout.estimatedWidth <= topBox.maxWidth);
  assert.ok(layout.estimatedHeight <= topBox.maxHeight);

  const styles = textRegionContainment(layout);
  assert.equal(styles.outer.overflow, 'hidden');
  assert.equal(styles.outer.boxSizing, 'border-box');
  assert.equal(styles.outer.left, topBox.x);
  assert.equal(styles.outer.top, topBox.y);
  assert.equal(styles.outer.width, topBox.maxWidth);
  assert.equal(styles.outer.height, topBox.maxHeight);
  assert.ok(styles.outer.left >= safe.x);
  assert.ok(styles.outer.top >= safe.y);
  assert.ok(styles.outer.left + styles.outer.width <= safe.x + safe.width);
  assert.ok(styles.outer.top + styles.outer.height <= safe.y + safe.height);
  assert.equal(styles.pill.overflow, 'hidden');
  assert.equal(styles.pill.maxHeight, '100%');
  assert.equal(styles.innerText.overflow, 'hidden');
  assert.equal(styles.innerText.WebkitLineClamp, layout.maxLines);
  assert.equal(styles.innerText.overflowWrap, 'anywhere');
  assert.equal(styles.innerText.maxHeight, topBox.maxHeight - 2 * topBox.paddingY);
});

test('fitTextToBox enforces safe-area bounds for very long unspaced words and oversized captions', () => {
  const safe = safeAreaRect();
  const bottomBox = captionTextBox(safe);

  // Medium-long unspaced token shrinks and wraps cleanly without horizontal overflow.
  const longWord = 'supercalifragilisticexpialidocious'.repeat(4);
  const longWordLayout = fitTextToBox(longWord, bottomBox);
  assert.ok(longWordLayout.lines.length > 1);
  assert.ok(longWordLayout.lines.length <= longWordLayout.maxLines);
  for (const line of longWordLayout.lines) {
    assert.ok(Array.from(line).length <= longWordLayout.maxCharsPerLine);
  }
  assert.ok(longWordLayout.estimatedWidth <= bottomBox.maxWidth);
  assert.ok(longWordLayout.estimatedHeight <= bottomBox.maxHeight);

  // Extreme unspaced token clamps vertically with ellipsis at minFontSize.
  const extremeWord = 'W'.repeat(2000);
  const extremeLayout = fitTextToBox(extremeWord, bottomBox);
  assert.equal(extremeLayout.fontSize, bottomBox.minFontSize);
  assert.equal(extremeLayout.truncated, true);
  assert.equal(extremeLayout.lines.length, extremeLayout.maxLines);
  for (const line of extremeLayout.lines) {
    assert.ok(Array.from(line).length <= extremeLayout.maxCharsPerLine);
  }
  assert.ok(extremeLayout.text.endsWith('…'));
  assert.ok(extremeLayout.estimatedWidth <= bottomBox.maxWidth);
  assert.ok(extremeLayout.estimatedHeight <= bottomBox.maxHeight);

  // Multi-word oversized caption stays bounded inside captionTextBox.
  const manyWords: WordTiming[] = Array.from({length: 200}, (_, index) => ({
    word: `caption${index}`,
    startSec: index * 0.01,
    endSec: (index + 1) * 0.01,
  }));
  const lines = groupWordsIntoLines(manyWords, 200);
  const oversizedCaption = fitTextToBox(lines[0].text, bottomBox);
  assert.equal(oversizedCaption.truncated, true);
  assert.ok(oversizedCaption.estimatedWidth <= bottomBox.maxWidth);
  assert.ok(oversizedCaption.estimatedHeight <= bottomBox.maxHeight);

  const styles = textRegionContainment(oversizedCaption);
  assert.equal(styles.outer.overflow, 'hidden');
  assert.ok(styles.outer.top >= safe.y);
  assert.ok(styles.outer.top + styles.outer.height <= safe.y + safe.height);
  assert.equal(styles.innerText.overflow, 'hidden');
  assert.equal(styles.innerText.WebkitLineClamp, oversizedCaption.maxLines);
});
