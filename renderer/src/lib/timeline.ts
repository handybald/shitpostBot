export const FPS = 30;
export const WIDTH = 1080;
export const HEIGHT = 1920;
export const MIN_DURATION_SEC = 10.0;
export const MAX_DURATION_SEC = 15.0;
export const MIN_SCENES = 1;
export const MAX_SCENES = 4;
export const FRAME_TOLERANCE_SEC = 1 / FPS;
export const FADE_FRAMES = 9;
export const FLASH_FRAMES = 6;
export const MUSIC_BASE_VOLUME = 0.25;
export const MUSIC_FADE_FRAMES = FPS;

const FLOAT_EPS = 1e-9;

export const LANGUAGES = ['tr', 'en'] as const;
export type Language = (typeof LANGUAGES)[number];

export const ASSET_SOURCES = ['mflux', 'local', 'ai_video'] as const;
export type AssetSource = (typeof ASSET_SOURCES)[number];

export const MOTION_PRESETS = [
  'push_in',
  'pull_out',
  'pan_left',
  'pan_right',
  'parallax',
  'static',
] as const;
export type MotionPreset = (typeof MOTION_PRESETS)[number];

export const TRANSITIONS = ['cut', 'fade', 'flash'] as const;
export type Transition = (typeof TRANSITIONS)[number];

export const COLOR_GRADES = [
  'neutral',
  'high_contrast',
  'cinematic_dark',
  'warm_film',
  'cold_noir',
  'monochrome',
  'vibrant',
] as const;
export type ColorGrade = (typeof COLOR_GRADES)[number];

export type AssetKind = 'image' | 'video';

export type Scene = {
  scene_id: string;
  start_sec: number;
  end_sec: number;
  duration_sec: number;
  visual_prompt: string;
  negative_prompt: string;
  asset_source: AssetSource;
  asset_path: string;
  motion_preset: MotionPreset;
  transition: Transition;
  color_grade: ColorGrade;
  on_screen_text: string | null;
};

export const CAPTION_STYLES = ['default', 'edit'] as const;
export type CaptionStyle = (typeof CAPTION_STYLES)[number];
export const MAX_PUNCHLINE_WORDS = 6;

export type ContentPlan = {
  caption_style: CaptionStyle;
  punchline_words: string[] | null;
  plan_id: string;
  language: Language;
  duration_sec: number;
  fps: 30;
  width: 1080;
  height: 1920;
  seed: number;
  scenes: Scene[];
  hook: string;
  caption: string;
  music_path: string | null;
  voiceover_text: string | null;
  voiceover_audio_path: string | null;
  accessibility_description: string | null;
};

export type WordTiming = {
  word: string;
  startSec: number;
  endSec: number;
};

export type ReelProps = {
  plan: ContentPlan;
  captions?: WordTiming[];
  maxWordsPerLine?: number;
};

export type SceneFrameRange = {
  sceneId: string;
  startFrame: number;
  endFrame: number;
};

const LANGUAGE_SET: ReadonlySet<string> = new Set(LANGUAGES);
const ASSET_SOURCE_SET: ReadonlySet<string> = new Set(ASSET_SOURCES);
const MOTION_PRESET_SET: ReadonlySet<string> = new Set(MOTION_PRESETS);
const TRANSITION_SET: ReadonlySet<string> = new Set(TRANSITIONS);
const COLOR_GRADE_SET: ReadonlySet<string> = new Set(COLOR_GRADES);

const IMAGE_EXTENSIONS: ReadonlySet<string> = new Set([
  '.png',
  '.jpg',
  '.jpeg',
  '.webp',
]);

const VIDEO_EXTENSIONS: ReadonlySet<string> = new Set([
  '.mp4',
  '.mov',
  '.m4v',
  '.mkv',
  '.webm',
]);

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function requireNonBlankString(value: unknown, fieldName: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`${fieldName} must be a non-empty string`);
  }
  return value;
}

function optionalString(value: unknown, fieldName: string): string | null {
  if (value === undefined || value === null) {
    return null;
  }
  if (typeof value !== 'string') {
    throw new Error(`${fieldName} must be a string or null`);
  }
  return value;
}

function requireFiniteNumber(value: unknown, fieldName: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error(`${fieldName} must be a finite number`);
  }
  return value;
}

export function validateRelativeAssetPath(
  rawPath: unknown,
  fieldName: string,
): string {
  if (typeof rawPath !== 'string' || rawPath.trim().length === 0) {
    throw new Error(`${fieldName} must be a non-empty relative path`);
  }
  if (rawPath.includes('\0')) {
    throw new Error(`${fieldName} must not contain null bytes`);
  }
  if (/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(rawPath)) {
    throw new Error(`${fieldName} must be a local relative path, not a URL: ${rawPath}`);
  }
  if (
    rawPath.startsWith('/') ||
    rawPath.startsWith('\\') ||
    /^[a-zA-Z]:/.test(rawPath) ||
    rawPath === '~' ||
    rawPath.startsWith('~/') ||
    rawPath.startsWith('~\\')
  ) {
    throw new Error(`${fieldName} must be a relative path, not absolute: ${rawPath}`);
  }
  const segments = rawPath.split(/[\\/]/);
  if (segments.some((segment) => segment === '..')) {
    throw new Error(`${fieldName} must not contain '..' path segments: ${rawPath}`);
  }
  return rawPath;
}

export function assetKind(assetPath: string): AssetKind {
  const normalized = assetPath.trim();
  const lastSlash = Math.max(normalized.lastIndexOf('/'), normalized.lastIndexOf('\\'));
  const baseName = lastSlash >= 0 ? normalized.slice(lastSlash + 1) : normalized;
  const dotIndex = baseName.lastIndexOf('.');
  if (dotIndex <= 0) {
    throw new Error(`Unsupported asset extension for path: ${assetPath}`);
  }
  const ext = baseName.slice(dotIndex).toLowerCase();
  if (IMAGE_EXTENSIONS.has(ext)) {
    return 'image';
  }
  if (VIDEO_EXTENSIONS.has(ext)) {
    return 'video';
  }
  throw new Error(`Unsupported asset extension '${ext}' for path: ${assetPath}`);
}

export function secToFrame(sec: number): number {
  return Math.round(sec * FPS);
}

export function planFrameCount(plan: Pick<ContentPlan, 'duration_sec'>): number {
  return secToFrame(plan.duration_sec);
}

export function sceneFrameRanges(
  plan: Pick<ContentPlan, 'duration_sec' | 'scenes'>,
): SceneFrameRange[] {
  if (plan.scenes.length === 0) {
    throw new Error('plan.scenes must not be empty');
  }
  const totalFrames = planFrameCount(plan);
  const ranges: SceneFrameRange[] = [];

  for (let i = 0; i < plan.scenes.length; i += 1) {
    const scene = plan.scenes[i];
    const startFrame = i === 0 ? 0 : ranges[i - 1].endFrame;
    const isLast = i === plan.scenes.length - 1;
    const endFrame = isLast ? totalFrames : secToFrame(scene.end_sec);

    if (endFrame - startFrame < 1) {
      throw new Error(
        `Scene '${scene.scene_id}' resolves to fewer than 1 frame (${startFrame}..${endFrame})`,
      );
    }

    ranges.push({
      sceneId: scene.scene_id,
      startFrame,
      endFrame,
    });
  }

  return ranges;
}

function parseScene(raw: unknown, index: number): Scene {
  const prefix = `plan.scenes[${index}]`;
  if (!isPlainObject(raw)) {
    throw new Error(`${prefix} must be an object`);
  }

  const scene_id = requireNonBlankString(raw.scene_id, `${prefix}.scene_id`);
  const start_sec = requireFiniteNumber(raw.start_sec, `${prefix}.start_sec`);
  const end_sec = requireFiniteNumber(raw.end_sec, `${prefix}.end_sec`);
  const duration_sec = requireFiniteNumber(raw.duration_sec, `${prefix}.duration_sec`);

  if (start_sec < 0) {
    throw new Error(`${prefix}.start_sec must be >= 0 (got ${start_sec})`);
  }
  if (end_sec <= start_sec) {
    throw new Error(
      `${prefix} must satisfy end_sec > start_sec (got start_sec=${start_sec}, end_sec=${end_sec})`,
    );
  }
  if (duration_sec <= 0) {
    throw new Error(`${prefix}.duration_sec must be > 0 (got ${duration_sec})`);
  }
  const span = end_sec - start_sec;
  if (Math.abs(span - duration_sec) > FRAME_TOLERANCE_SEC + FLOAT_EPS) {
    throw new Error(
      `${prefix}.duration_sec (${duration_sec}) differs from end_sec - start_sec (${span}) by more than 1/30 s`,
    );
  }

  const visual_prompt = requireNonBlankString(raw.visual_prompt, `${prefix}.visual_prompt`);
  let negative_prompt = '';
  if (raw.negative_prompt !== undefined) {
    if (typeof raw.negative_prompt !== 'string') {
      throw new Error(`${prefix}.negative_prompt must be a string`);
    }
    negative_prompt = raw.negative_prompt;
  }

  if (typeof raw.asset_source !== 'string' || !ASSET_SOURCE_SET.has(raw.asset_source)) {
    throw new Error(`${prefix}.asset_source is invalid: ${String(raw.asset_source)}`);
  }
  const asset_source = raw.asset_source as AssetSource;

  if (raw.asset_path === null || raw.asset_path === undefined) {
    throw new Error(`${prefix}.asset_path is required for rendering`);
  }
  const asset_path = validateRelativeAssetPath(raw.asset_path, `${prefix}.asset_path`);
  assetKind(asset_path);

  if (typeof raw.motion_preset !== 'string' || !MOTION_PRESET_SET.has(raw.motion_preset)) {
    throw new Error(`${prefix}.motion_preset is invalid: ${String(raw.motion_preset)}`);
  }
  const motion_preset = raw.motion_preset as MotionPreset;

  if (typeof raw.transition !== 'string' || !TRANSITION_SET.has(raw.transition)) {
    throw new Error(`${prefix}.transition is invalid: ${String(raw.transition)}`);
  }
  const transition = raw.transition as Transition;

  const rawGrade = raw.color_grade === undefined ? 'neutral' : raw.color_grade;
  if (typeof rawGrade !== 'string' || !COLOR_GRADE_SET.has(rawGrade)) {
    throw new Error(`${prefix}.color_grade is invalid: ${String(rawGrade)}`);
  }
  const color_grade = rawGrade as ColorGrade;

  const on_screen_text = optionalString(raw.on_screen_text, `${prefix}.on_screen_text`);

  return {
    scene_id,
    start_sec,
    end_sec,
    duration_sec,
    visual_prompt,
    negative_prompt,
    asset_source,
    asset_path,
    motion_preset,
    transition,
    color_grade,
    on_screen_text,
  };
}

export function parseContentPlan(raw: unknown): ContentPlan {
  if (!isPlainObject(raw)) {
    throw new Error('plan must be an object');
  }

  const plan_id = requireNonBlankString(raw.plan_id, 'plan.plan_id');

  if (typeof raw.language !== 'string' || !LANGUAGE_SET.has(raw.language)) {
    throw new Error(`plan.language is invalid: ${String(raw.language)}`);
  }
  const language = raw.language as Language;

  const duration_sec = requireFiniteNumber(raw.duration_sec, 'plan.duration_sec');
  if (duration_sec < MIN_DURATION_SEC - FLOAT_EPS || duration_sec > MAX_DURATION_SEC + FLOAT_EPS) {
    throw new Error(
      `plan.duration_sec must be between ${MIN_DURATION_SEC} and ${MAX_DURATION_SEC} s (got ${duration_sec})`,
    );
  }

  const fps = raw.fps === undefined ? FPS : raw.fps;
  if (fps !== FPS) {
    throw new Error(`plan.fps must be ${FPS} (got ${String(fps)})`);
  }

  const width = raw.width === undefined ? WIDTH : raw.width;
  if (width !== WIDTH) {
    throw new Error(`plan.width must be ${WIDTH} (got ${String(width)})`);
  }

  const height = raw.height === undefined ? HEIGHT : raw.height;
  if (height !== HEIGHT) {
    throw new Error(`plan.height must be ${HEIGHT} (got ${String(height)})`);
  }

  if (
    typeof raw.seed !== 'number' ||
    !Number.isInteger(raw.seed) ||
    raw.seed < 0
  ) {
    throw new Error(`plan.seed must be a non-negative integer (got ${String(raw.seed)})`);
  }
  const seed = raw.seed;

  if (!Array.isArray(raw.scenes)) {
    throw new Error('plan.scenes must be an array');
  }
  if (raw.scenes.length < MIN_SCENES || raw.scenes.length > MAX_SCENES) {
    throw new Error(
      `plan.scenes must contain between ${MIN_SCENES} and ${MAX_SCENES} scenes (got ${raw.scenes.length})`,
    );
  }

  const scenes = raw.scenes.map((sceneRaw, idx) => parseScene(sceneRaw, idx));

  const seenIds = new Set<string>();
  for (const scene of scenes) {
    if (seenIds.has(scene.scene_id)) {
      throw new Error(`Duplicate scene_id: '${scene.scene_id}'`);
    }
    seenIds.add(scene.scene_id);
  }

  if (Math.abs(scenes[0].start_sec) > FLOAT_EPS) {
    throw new Error(
      `First scene must start at 0.0 s (got start_sec=${scenes[0].start_sec})`,
    );
  }

  for (let i = 1; i < scenes.length; i += 1) {
    const prev = scenes[i - 1];
    const curr = scenes[i];
    if (curr.start_sec < prev.start_sec) {
      throw new Error(
        `Scenes are out of order: '${curr.scene_id}' starts at ${curr.start_sec} s before '${prev.scene_id}' at ${prev.start_sec} s`,
      );
    }
    if (curr.start_sec < prev.end_sec - FLOAT_EPS) {
      throw new Error(
        `Scenes overlap: '${curr.scene_id}' starts at ${curr.start_sec} s before '${prev.scene_id}' ends at ${prev.end_sec} s`,
      );
    }
    if (curr.start_sec - prev.end_sec > FRAME_TOLERANCE_SEC + FLOAT_EPS) {
      throw new Error(
        `Gap between scenes exceeds 1/30 s: '${prev.scene_id}' ends at ${prev.end_sec} s and '${curr.scene_id}' starts at ${curr.start_sec} s`,
      );
    }
  }

  const totalSceneDuration = scenes.reduce((acc, s) => acc + s.duration_sec, 0);
  if (Math.abs(totalSceneDuration - duration_sec) > FRAME_TOLERANCE_SEC + FLOAT_EPS) {
    throw new Error(
      `Sum of scene durations (${totalSceneDuration}) differs from plan.duration_sec (${duration_sec}) by more than 1/30 s`,
    );
  }

  const finalEnd = scenes[scenes.length - 1].end_sec;
  if (Math.abs(finalEnd - duration_sec) > FRAME_TOLERANCE_SEC + FLOAT_EPS) {
    throw new Error(
      `Final scene end_sec (${finalEnd}) differs from plan.duration_sec (${duration_sec}) by more than 1/30 s`,
    );
  }

  const caption_style = raw.caption_style === undefined ? 'default' : raw.caption_style;
  if (caption_style !== 'default' && caption_style !== 'edit') {
    throw new Error('Invalid caption_style');
  }
  let punchline_words: string[] | null = null;
  if (raw.punchline_words !== undefined && raw.punchline_words !== null) {
    if (!Array.isArray(raw.punchline_words) || raw.punchline_words.length < 1 || raw.punchline_words.length > MAX_PUNCHLINE_WORDS) {
      throw new Error('punchline_words requires 1–6 words');
    }
    punchline_words = raw.punchline_words.map((word) => {
      const cleaned = requireNonBlankString(word, 'punchline_words').trim();
      if (cleaned.split(/\s+/u).length !== 1) throw new Error('punchline_words requires individual words');
      return cleaned;
    });
  }
  const hook = requireNonBlankString(raw.hook, 'plan.hook');
  const caption = requireNonBlankString(raw.caption, 'plan.caption');

  const music_path =
    raw.music_path === undefined || raw.music_path === null
      ? null
      : validateRelativeAssetPath(raw.music_path, 'plan.music_path');
  const voiceover_audio_path =
    raw.voiceover_audio_path === undefined || raw.voiceover_audio_path === null
      ? null
      : validateRelativeAssetPath(raw.voiceover_audio_path, 'plan.voiceover_audio_path');
  const voiceover_text = optionalString(raw.voiceover_text, 'plan.voiceover_text');
  const accessibility_description = optionalString(
    raw.accessibility_description,
    'plan.accessibility_description',
  );

  const plan: ContentPlan = {
    caption_style,
    punchline_words,
    plan_id,
    language,
    duration_sec,
    fps: FPS,
    width: WIDTH,
    height: HEIGHT,
    seed,
    scenes,
    hook,
    caption,
    music_path,
    voiceover_text,
    voiceover_audio_path,
    accessibility_description,
  };

  // Ensure every scene maps to >= 1 integer frame.
  sceneFrameRanges(plan);

  return plan;
}

function parseWordTiming(raw: unknown, index: number): WordTiming {
  const prefix = `captions[${index}]`;
  if (!isPlainObject(raw)) {
    throw new Error(`${prefix} must be an object`);
  }
  if (typeof raw.word !== 'string') {
    throw new Error(`${prefix}.word must be a string`);
  }
  const startSec = requireFiniteNumber(raw.startSec, `${prefix}.startSec`);
  const endSec = requireFiniteNumber(raw.endSec, `${prefix}.endSec`);
  if (startSec < 0) {
    throw new Error(`${prefix}.startSec must be >= 0 (got ${startSec})`);
  }
  if (endSec < startSec) {
    throw new Error(`${prefix}.endSec (${endSec}) must be >= startSec (${startSec})`);
  }
  return {word: raw.word, startSec, endSec};
}

export function parseReelProps(raw: unknown): ReelProps {
  if (!isPlainObject(raw)) {
    throw new Error('ReelProps must be an object');
  }
  const plan = parseContentPlan(raw.plan);

  let captions: WordTiming[] | undefined;
  if (raw.captions !== undefined) {
    if (!Array.isArray(raw.captions)) {
      throw new Error('captions must be an array when provided');
    }
    captions = raw.captions.map((entry, idx) => parseWordTiming(entry, idx));
  }

  let maxWordsPerLine: number | undefined;
  if (raw.maxWordsPerLine !== undefined) {
    if (
      typeof raw.maxWordsPerLine !== 'number' ||
      !Number.isInteger(raw.maxWordsPerLine) ||
      raw.maxWordsPerLine < 1
    ) {
      throw new Error('maxWordsPerLine must be a positive integer when provided');
    }
    maxWordsPerLine = raw.maxWordsPerLine;
  }

  return {
    plan,
    ...(captions !== undefined ? {captions} : {}),
    ...(maxWordsPerLine !== undefined ? {maxWordsPerLine} : {}),
  };
}

export function transitionInOpacity(
  transition: Transition,
  frameInScene: number,
  isFirstScene: boolean,
): number {
  if (isFirstScene || transition !== 'fade') {
    return 1;
  }
  if (frameInScene <= 0) {
    return 0;
  }
  if (frameInScene >= FADE_FRAMES) {
    return 1;
  }
  return frameInScene / FADE_FRAMES;
}

export function flashOpacity(
  frame: number,
  ranges: readonly SceneFrameRange[],
  transitions: readonly Transition[],
): number {
  let maxOpacity = 0;
  const count = Math.min(ranges.length, transitions.length);
  for (let i = 1; i < count; i += 1) {
    if (transitions[i] !== 'flash') {
      continue;
    }
    const delta = frame - ranges[i].startFrame;
    if (delta >= 0 && delta < FLASH_FRAMES) {
      const opacity = (FLASH_FRAMES - delta) / FLASH_FRAMES;
      if (opacity > maxOpacity) {
        maxOpacity = opacity;
      }
    }
  }
  return maxOpacity;
}

export function musicVolume(frame: number, totalFrames: number): number {
  if (totalFrames <= 0 || frame < 0 || frame >= totalFrames) {
    return 0;
  }
  const fadeFrames = Math.min(MUSIC_FADE_FRAMES, Math.floor(totalFrames / 2));
  if (fadeFrames <= 0) {
    return MUSIC_BASE_VOLUME;
  }
  const fadeIn = frame < fadeFrames ? frame / fadeFrames : 1;
  const remaining = totalFrames - 1 - frame;
  const fadeOut = remaining < fadeFrames ? remaining / fadeFrames : 1;
  return MUSIC_BASE_VOLUME * Math.min(fadeIn, fadeOut);
}

export function shouldUseSceneVideoAudio(plan: ContentPlan): boolean {
  return plan.music_path === null && plan.voiceover_audio_path === null &&
    plan.scenes.length === 1 && assetKind(plan.scenes[0].asset_path) === 'video';
}
