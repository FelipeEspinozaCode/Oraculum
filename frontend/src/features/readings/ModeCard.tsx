"use client";

import { motion } from "motion/react";
import Link from "next/link";

import { cardInteraction } from "@/lib/motion/variants";

import { ModeSigil } from "./ModeSigil";
import type { ReadingMode } from "./modes";

type ModeCardProps = {
  mode: ReadingMode;
  index: number;
};

export function ModeCard({ mode, index }: ModeCardProps) {
  const isEnabled = mode.availability === "enabled";

  const card = (
    <motion.article
      data-mode={mode.id}
      data-interactive={isEnabled}
      initial="rest"
      animate="rest"
      variants={cardInteraction}
      whileHover={isEnabled ? "hover" : undefined}
      whileTap={isEnabled ? "tap" : undefined}
      className="mode-surface flex h-full flex-col rounded-[1.75rem] p-6 sm:p-7"
    >
      <div className="flex items-start justify-between gap-4">
        <span className="font-display text-xs tracking-[0.28em] text-mist/60">
          0{index + 1}
        </span>
        <span
          className={`rounded-full border px-3 py-1 text-[0.62rem] font-semibold uppercase tracking-[0.16em] ${
            isEnabled
              ? "border-white/15 text-parchment/75"
              : "border-white/8 text-mist/55"
          }`}
        >
          {isEnabled ? "Ruta preparada" : "Próximamente"}
        </span>
      </div>

      <div className="mt-7 flex items-center gap-4">
        <span className="flex size-16 shrink-0 items-center justify-center rounded-2xl border border-white/8 bg-black/20">
          <ModeSigil mode={mode.id} className="mode-sigil size-10" />
        </span>
        <div>
          <p className="mode-accent-text text-[0.65rem] font-semibold uppercase tracking-[0.22em]">
            {mode.eyebrow}
          </p>
          <h3 className="mt-1 font-display text-2xl font-semibold text-parchment">
            {mode.name}
          </h3>
        </div>
      </div>

      <p className="mt-5 flex-1 text-sm leading-6 text-mist">{mode.summary}</p>

      <div className="mt-7 flex items-center justify-between border-t border-white/8 pt-5">
        <span className="text-xs font-semibold uppercase tracking-[0.18em] text-parchment/75">
          {isEnabled ? "Entrar al módulo" : "Aún no disponible"}
        </span>
        <span
          aria-hidden="true"
          className="mode-accent-text flex size-9 items-center justify-center rounded-full border border-white/10 text-lg transition-transform duration-300 group-hover:translate-x-1"
        >
          {isEnabled ? "→" : "·"}
        </span>
      </div>
    </motion.article>
  );

  if (!isEnabled) {
    return (
      <div aria-disabled="true" className="h-full">
        {card}
      </div>
    );
  }

  return (
    <Link
      href={`/lecturas/${mode.id}/`}
      aria-label={`Abrir el módulo de ${mode.name}`}
      className="group block h-full rounded-[1.75rem]"
    >
      {card}
    </Link>
  );
}
