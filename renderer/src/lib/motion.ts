import {HEIGHT, WIDTH, type MotionPreset} from './timeline';

export type MotionTransform = {
  scale: number;
  translateX: number;
  translateY: number;
};

export function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function clamp01(value: number): number {
  if (!Number.isFinite(value)) {
    return 0;
  }
  if (value <= 0) {
    return 0;
  }
  if (value >= 1) {
    return 1;
  }
  return value;
}

export function easeInOutCubic(t: number): number {
  const x = clamp01(t);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

export function motionTransform(
  preset: MotionPreset,
  progress: number,
  seed: number,
): MotionTransform {
  const eased = easeInOutCubic(progress);

  switch (preset) {
    case 'static':
      return {scale: 1, translateX: 0, translateY: 0};

    case 'push_in':
      return {
        scale: 1.0 + 0.15 * eased,
        translateX: 0,
        translateY: 0,
      };

    case 'pull_out':
      return {
        scale: 1.0 + 0.15 * (1 - eased),
        translateX: 0,
        translateY: 0,
      };

    case 'pan_left': {
      const scale = 1.12;
      const maxX = ((scale - 1) * WIDTH) / 2;
      return {
        scale,
        translateX: maxX * (1 - 2 * eased),
        translateY: 0,
      };
    }

    case 'pan_right': {
      const scale = 1.12;
      const maxX = ((scale - 1) * WIDTH) / 2;
      return {
        scale,
        translateX: maxX * (2 * eased - 1),
        translateY: 0,
      };
    }

    case 'parallax': {
      const minScale = 1.08;
      const scale = minScale + 0.06 * eased;
      const rand = mulberry32(seed);
      const signX = rand() < 0.5 ? -1 : 1;
      const signY = rand() < 0.5 ? -1 : 1;
      const factorX = 0.55 + 0.35 * rand();
      const factorY = 0.55 + 0.35 * rand();
      const safeMaxX = ((minScale - 1) * WIDTH) / 2;
      const safeMaxY = ((minScale - 1) * HEIGHT) / 2;
      return {
        scale,
        translateX: signX * safeMaxX * factorX * (2 * eased - 1),
        translateY: signY * safeMaxY * factorY * (2 * eased - 1),
      };
    }
  }
}
