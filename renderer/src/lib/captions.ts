import {HEIGHT, WIDTH, type WordTiming, type ContentPlan} from './timeline';

export const SAFE_AREA = {
  top: 220,
  bottom: 420,
  left: 60,
  right: 60,
} as const;

export type SafeAreaRect = {
  x: number;
  y: number;
  width: number;
  height: number;
};

export type CaptionLine = {
  text: string;
  words: WordTiming[];
  startSec: number;
  endSec: number;
};

export type TextBoxSpec = {
  x: number;
  y: number;
  maxWidth: number;
  maxHeight: number;
  paddingX: number;
  paddingY: number;
  maxFontSize: number;
  minFontSize: number;
  fontSizeStep: number;
  lineHeight: number;
  charWidthRatio: number;
};

export type FittedTextLayout = {
  text: string;
  lines: string[];
  fontSize: number;
  maxLines: number;
  maxCharsPerLine: number;
  estimatedWidth: number;
  estimatedHeight: number;
  truncated: boolean;
  box: TextBoxSpec;
};

export type TextRegionContainment = {
  outer: {
    position: 'absolute';
    left: number;
    top: number;
    width: number;
    height: number;
    overflow: 'hidden';
    boxSizing: 'border-box';
  };
  pill: {
    padding: string;
    maxWidth: '100%';
    maxHeight: '100%';
    overflow: 'hidden';
    boxSizing: 'border-box';
  };
  innerText: {
    fontSize: number;
    lineHeight: number;
    maxHeight: number;
    overflow: 'hidden';
    display: '-webkit-box';
    WebkitBoxOrient: 'vertical';
    WebkitLineClamp: number;
    overflowWrap: 'anywhere';
    wordBreak: 'break-word';
    whiteSpace: 'pre-line';
  };
};

const SENTENCE_END_RE = /[.!?…]["'”’)\]]*$/u;

export function safeAreaRect(): SafeAreaRect {
  return {
    x: SAFE_AREA.left,
    y: SAFE_AREA.top,
    width: WIDTH - SAFE_AREA.left - SAFE_AREA.right,
    height: HEIGHT - SAFE_AREA.top - SAFE_AREA.bottom,
  };
}

export function onScreenTextBox(safeRect: SafeAreaRect = safeAreaRect()): TextBoxSpec {
  const maxHeight = Math.floor(safeRect.height * 0.4);
  return {
    x: safeRect.x,
    y: safeRect.y,
    maxWidth: safeRect.width,
    maxHeight,
    paddingX: 28,
    paddingY: 16,
    maxFontSize: 54,
    minFontSize: 28,
    fontSizeStep: 2,
    lineHeight: 1.2,
    charWidthRatio: 0.62,
  };
}

export function captionTextBox(safeRect: SafeAreaRect = safeAreaRect()): TextBoxSpec {
  const maxHeight = Math.floor(safeRect.height * 0.35);
  return {
    x: safeRect.x,
    y: safeRect.y + safeRect.height - maxHeight,
    maxWidth: safeRect.width,
    maxHeight,
    paddingX: 26,
    paddingY: 14,
    maxFontSize: 64,
    minFontSize: 32,
    fontSizeStep: 2,
    lineHeight: 1.15,
    charWidthRatio: 0.68,
  };
}

function wrapTokens(tokens: readonly string[], maxCharsPerLine: number): string[] {
  const lines: string[] = [];
  let current = '';
  let currentLen = 0;

  for (const token of tokens) {
    const chars = Array.from(token);
    if (chars.length > maxCharsPerLine) {
      if (currentLen > 0) {
        lines.push(current);
        current = '';
        currentLen = 0;
      }
      for (let offset = 0; offset < chars.length; offset += maxCharsPerLine) {
        const chunkChars = chars.slice(offset, offset + maxCharsPerLine);
        const chunk = chunkChars.join('');
        const isLastChunk = offset + maxCharsPerLine >= chars.length;
        if (isLastChunk && chunkChars.length < maxCharsPerLine) {
          current = chunk;
          currentLen = chunkChars.length;
        } else {
          lines.push(chunk);
        }
      }
      continue;
    }

    if (currentLen === 0) {
      current = token;
      currentLen = chars.length;
    } else if (currentLen + 1 + chars.length <= maxCharsPerLine) {
      current = `${current} ${token}`;
      currentLen += 1 + chars.length;
    } else {
      lines.push(current);
      current = token;
      currentLen = chars.length;
    }
  }

  if (currentLen > 0) {
    lines.push(current);
  }
  return lines;
}

function clampLinesWithEllipsis(
  lines: readonly string[],
  maxLines: number,
  maxCharsPerLine: number,
): string[] {
  const kept = lines.slice(0, maxLines);
  const lastIndex = kept.length - 1;
  if (lastIndex < 0) {
    return [];
  }
  if (maxCharsPerLine <= 1) {
    kept[lastIndex] = '…';
    return kept;
  }
  const lastChars = Array.from(kept[lastIndex]);
  const base =
    lastChars.length >= maxCharsPerLine
      ? lastChars.slice(0, maxCharsPerLine - 1).join('').trimEnd()
      : kept[lastIndex].trimEnd();
  kept[lastIndex] = `${base}…`;
  return kept;
}

export function fitTextToBox(text: string, box: TextBoxSpec): FittedTextLayout {
  const normalized = text.trim().replace(/\s+/g, ' ');
  const innerWidth = Math.max(1, box.maxWidth - 2 * box.paddingX);
  const innerHeight = Math.max(1, box.maxHeight - 2 * box.paddingY);
  const step = Math.max(1, Math.floor(box.fontSizeStep));

  const metricsFor = (fontSize: number) => {
    const maxCharsPerLine = Math.max(
      1,
      Math.floor(innerWidth / (fontSize * box.charWidthRatio)),
    );
    const maxLines = Math.max(
      1,
      Math.floor(innerHeight / (fontSize * box.lineHeight)),
    );
    return {maxCharsPerLine, maxLines};
  };

  if (normalized.length === 0) {
    const {maxCharsPerLine, maxLines} = metricsFor(box.maxFontSize);
    return {
      text: '',
      lines: [],
      fontSize: box.maxFontSize,
      maxLines,
      maxCharsPerLine,
      estimatedWidth: 0,
      estimatedHeight: 0,
      truncated: false,
      box,
    };
  }

  const tokens = normalized.split(' ');
  const measure = (lines: readonly string[], fontSize: number) => {
    const longest = lines.reduce(
      (max, line) => Math.max(max, Array.from(line).length),
      0,
    );
    return {
      estimatedWidth: longest * fontSize * box.charWidthRatio + 2 * box.paddingX,
      estimatedHeight: lines.length * fontSize * box.lineHeight + 2 * box.paddingY,
    };
  };

  for (
    let fontSize = box.maxFontSize;
    fontSize >= box.minFontSize;
    fontSize -= step
  ) {
    const {maxCharsPerLine, maxLines} = metricsFor(fontSize);
    const wrapped = wrapTokens(tokens, maxCharsPerLine);
    if (wrapped.length <= maxLines) {
      const {estimatedWidth, estimatedHeight} = measure(wrapped, fontSize);
      return {
        text: wrapped.join('\n'),
        lines: wrapped,
        fontSize,
        maxLines,
        maxCharsPerLine,
        estimatedWidth,
        estimatedHeight,
        truncated: false,
        box,
      };
    }
  }

  const fontSize = box.minFontSize;
  const {maxCharsPerLine, maxLines} = metricsFor(fontSize);
  const wrapped = wrapTokens(tokens, maxCharsPerLine);
  const clamped =
    wrapped.length > maxLines
      ? clampLinesWithEllipsis(wrapped, maxLines, maxCharsPerLine)
      : wrapped;
  const {estimatedWidth, estimatedHeight} = measure(clamped, fontSize);
  return {
    text: clamped.join('\n'),
    lines: clamped,
    fontSize,
    maxLines,
    maxCharsPerLine,
    estimatedWidth,
    estimatedHeight,
    truncated: wrapped.length > maxLines,
    box,
  };
}

export function textRegionContainment(
  layout: FittedTextLayout,
): TextRegionContainment {
  const {box} = layout;
  const innerMaxHeight = Math.max(1, box.maxHeight - 2 * box.paddingY);
  return {
    outer: {
      position: 'absolute',
      left: box.x,
      top: box.y,
      width: box.maxWidth,
      height: box.maxHeight,
      overflow: 'hidden',
      boxSizing: 'border-box',
    },
    pill: {
      padding: `${box.paddingY}px ${box.paddingX}px`,
      maxWidth: '100%',
      maxHeight: '100%',
      overflow: 'hidden',
      boxSizing: 'border-box',
    },
    innerText: {
      fontSize: layout.fontSize,
      lineHeight: box.lineHeight,
      maxHeight: innerMaxHeight,
      overflow: 'hidden',
      display: '-webkit-box',
      WebkitBoxOrient: 'vertical',
      WebkitLineClamp: layout.maxLines,
      overflowWrap: 'anywhere',
      wordBreak: 'break-word',
      whiteSpace: 'pre-line',
    },
  };
}

export function groupWordsIntoLines(
  words: readonly WordTiming[],
  maxWordsPerLine = 4,
): CaptionLine[] {
  const limit = Math.max(1, Math.floor(maxWordsPerLine));
  const lines: CaptionLine[] = [];
  let current: WordTiming[] = [];

  const flush = (): void => {
    if (current.length === 0) {
      return;
    }
    lines.push({
      text: current.map((entry) => entry.word).join(' '),
      words: current,
      startSec: current[0].startSec,
      endSec: current[current.length - 1].endSec,
    });
    current = [];
  };

  for (const entry of words) {
    const trimmed = entry.word.trim();
    if (trimmed.length === 0) {
      continue;
    }
    current.push({
      word: trimmed,
      startSec: entry.startSec,
      endSec: entry.endSec,
    });
    if (current.length >= limit || SENTENCE_END_RE.test(trimmed)) {
      flush();
    }
  }

  flush();
  return lines;
}

export function activeLineAt(
  lines: readonly CaptionLine[],
  tSec: number,
  holdSec = 0.15,
): CaptionLine | null {
  const safeHold = Math.max(0, holdSec);
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const nextStart =
      i + 1 < lines.length ? lines[i + 1].startSec : Number.POSITIVE_INFINITY;
    if (tSec >= line.startSec && tSec < nextStart && tSec <= line.endSec + safeHold) {
      return line;
    }
  }
  return null;
}

export const EDIT_FONT_STACK = "'Impact', 'Haettenschweiler', 'Arial Narrow Bold', sans-serif";
export const EDIT_HOOK_APPEAR_SEC = 0.05;
export const EDIT_PUNCHLINE_WINDOW_SEC = 3.5;
export const EDIT_MAX_PUNCHLINE_WORDS = 6;
export type EditHookCue = {text: string; stepIndex: number; startSec: number; endSec: number};
export type EditPunchlineCue = {word: string; wordIndex: number; isLast: boolean; startSec: number; endSec: number; fontSize: number};
export type EditCaptionTimeline = {hookCues: EditHookCue[]; punchlineCues: EditPunchlineCue[]; punchlineStartSec: number};

export function editHookBox(rect = safeAreaRect()): TextBoxSpec {
  return {...onScreenTextBox(rect), y: rect.y, maxHeight: Math.floor(rect.height * 0.28),
    maxFontSize: 96, minFontSize: 48, lineHeight: 1.05, charWidthRatio: 0.56};
}

export function editPunchlineBox(rect = safeAreaRect()): TextBoxSpec {
  return {...captionTextBox(rect), y: rect.y + Math.floor(rect.height * 0.34),
    maxHeight: Math.floor(rect.height * 0.32), maxFontSize: 132, minFontSize: 56,
    lineHeight: 1.02, charWidthRatio: 0.58};
}

export function splitHookIntoSteps(hook: string): string[] {
  const lines = hook.split('\n').map((line) => line.trim()).filter(Boolean);
  if (lines.length > 1) return [lines[0], lines.join('\n')];
  const words = hook.trim().split(/\s+/u);
  if (words.length < 3) return [words.join(' ')];
  const half = Math.floor(words.length / 2);
  const first = words.slice(0, half).join(' ');
  return [first, `${first}\n${words.slice(half).join(' ')}`];
}

export function extractEditPunchlineWords(plan: ContentPlan): string[] {
  return plan.punchline_words?.length ? plan.punchline_words :
    (plan.scenes[0]?.on_screen_text ?? '').trim().split(/\s+/u).filter(Boolean).slice(0, EDIT_MAX_PUNCHLINE_WORDS);
}

export function buildEditCaptionTimeline(plan: ContentPlan, rect = safeAreaRect()): EditCaptionTimeline {
  const words = extractEditPunchlineWords(plan);
  const punchlineStartSec = words.length ? Math.max(0.5, plan.duration_sec - EDIT_PUNCHLINE_WINDOW_SEC) : plan.duration_sec;
  const steps = splitHookIntoSteps(plan.hook);
  const step2 = Math.min(1, Math.max(0.4, punchlineStartSec * 0.2));
  const hookCues = steps.map((text, stepIndex) => ({text, stepIndex,
    startSec: stepIndex === 0 ? EDIT_HOOK_APPEAR_SEC : step2,
    endSec: stepIndex === steps.length - 1 ? punchlineStartSec : step2}));
  const box = editPunchlineBox(rect);
  // Width-fit individual uppercase words without wrapping or truncating them.
  const size = (word: string, target: number) => Math.min(target,
    (box.maxWidth - 2 * box.paddingX - 28) / (Array.from(word.toUpperCase()).length * box.charWidthRatio));
  const lastSize = words.length ? size(words[words.length - 1], 168) : 168;
  const unit = (plan.duration_sec - punchlineStartSec) / (words.length + 0.5);
  let cursor = punchlineStartSec;
  const punchlineCues = words.map((word, wordIndex) => {
    const isLast = wordIndex === words.length - 1;
    const startSec = cursor;
    cursor = isLast ? plan.duration_sec : cursor + unit;
    return {word, wordIndex, isLast, startSec, endSec: cursor,
      fontSize: isLast ? lastSize : Math.min(size(word, 132), lastSize * 0.9, Math.max(1, lastSize - 12))};
  });
  return {hookCues, punchlineCues, punchlineStartSec};
}

export function activeEditHookAt(cues: readonly EditHookCue[], tSec: number): EditHookCue | null {
  return cues.find((cue) => tSec >= cue.startSec && tSec < cue.endSec) ?? null;
}
export function activeEditPunchlineAt(cues: readonly EditPunchlineCue[], tSec: number): EditPunchlineCue | null {
  return cues.find((cue) => tSec >= cue.startSec && tSec < cue.endSec) ?? null;
}

/** Fit each explicit hook line separately so the two-step build keeps its line break. */
export function fitEditHook(text: string, box = editHookBox()): {text: string; fontSize: number} {
  const lines = text.toUpperCase().split('\n').filter(Boolean);
  const lineBox = {...box, maxHeight: Math.floor(box.maxHeight / Math.max(1, lines.length))};
  const fontSize = Math.min(box.maxFontSize, ...lines.map((line) => fitTextToBox(line, lineBox).fontSize));
  return {fontSize, text: lines.map((line) => fitTextToBox(line, {...lineBox, maxFontSize: fontSize}).text).join('\n')};
}
