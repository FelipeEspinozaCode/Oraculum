export const durations = {
  instant: 0.12,
  fast: 0.2,
  base: 0.35,
  slow: 0.65,
  cinematic: 1.1,
} as const;

export const EASE_OUT = [0.16, 1, 0.3, 1] as [number, number, number, number];
export const EASE_IN_OUT = [0.65, 0, 0.35, 1] as [number, number, number, number];

export const springs = {
  soft: { type: "spring", stiffness: 180, damping: 24, mass: 0.9 },
  snappy: { type: "spring", stiffness: 320, damping: 28, mass: 0.7 },
} as const;
