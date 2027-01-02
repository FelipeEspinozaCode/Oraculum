import type { ReactNode } from "react";

import type { ReadingModeId } from "./modes";

const SIGIL_PATHS: Record<ReadingModeId, ReactNode> = {
  tarot: (
    <>
      <rect x="17" y="10" width="24" height="38" rx="3" transform="rotate(-9 29 29)" opacity="0.45" />
      <rect x="23" y="14" width="24" height="38" rx="3" />
      <path d="M35 23.5 39.5 31 35 38.5 30.5 31Z" />
      <path d="M35 27v8M31 31h8" opacity="0.7" />
    </>
  ),
  runas: (
    <>
      <path d="M35 9v46" />
      <path d="M35 17 47 27 35 37" />
      <path d="M35 31 24 42" />
      <circle cx="35" cy="9" r="2.2" fill="currentColor" stroke="none" />
      <circle cx="47" cy="27" r="1.6" fill="currentColor" stroke="none" opacity="0.7" />
    </>
  ),
  "carta-astral": (
    <>
      <circle cx="35" cy="35" r="24" />
      <circle cx="35" cy="35" r="15" opacity="0.55" />
      <path d="M35 11v6M35 53v6M11 35h6M53 35h6" opacity="0.7" />
      <path d="M35 24 38.2 31.8 46 35l-7.8 3.2L35 46l-3.2-7.8L24 35l7.8-3.2Z" />
      <circle cx="35" cy="35" r="2.4" fill="currentColor" stroke="none" />
    </>
  ),
};

export function ModeSigil({ mode, className }: { mode: ReadingModeId; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 70 70"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {SIGIL_PATHS[mode]}
    </svg>
  );
}
