import type {ColorGrade} from './timeline';

const GRADE_FILTERS: Record<ColorGrade, string> = {
  neutral: 'none',
  high_contrast: 'contrast(1.25) saturate(1.1)',
  cinematic_dark: 'brightness(0.88) contrast(1.18) saturate(0.85)',
  warm_film: 'sepia(0.18) saturate(1.15) contrast(1.06) brightness(1.02)',
  cold_noir: 'saturate(0.65) contrast(1.2) brightness(0.92) hue-rotate(-12deg)',
  monochrome: 'grayscale(1) contrast(1.15)',
  vibrant: 'saturate(1.35) contrast(1.08) brightness(1.03)',
};

export function gradeFilter(grade: ColorGrade): string {
  const filter = GRADE_FILTERS[grade];
  if (filter === undefined) {
    throw new Error(`Unknown color grade: ${String(grade)}`);
  }
  return filter;
}
