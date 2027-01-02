import type { Variants } from "motion/react";

import { durations, EASE_OUT } from "./tokens";

export const staggerParent: Variants = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.08,
      delayChildren: 0.04,
    },
  },
};

export const fadeUp: Variants = {
  hidden: { opacity: 0, y: 16 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: durations.slow, ease: EASE_OUT },
  },
};

export const cardInteraction: Variants = {
  rest: { y: 0, scale: 1 },
  hover: {
    y: -6,
    scale: 1.01,
    transition: { duration: durations.base, ease: EASE_OUT },
  },
  tap: {
    y: 0,
    scale: 0.985,
    transition: { duration: durations.fast, ease: EASE_OUT },
  },
};
