"use client";

import { motion } from "motion/react";
import Link from "next/link";

import { fadeUp, staggerParent } from "@/lib/motion/variants";

import { ModeSigil } from "./ModeSigil";
import type { ReadingMode } from "./modes";

export function ReadingModeStage({ mode }: { mode: ReadingMode }) {
  const isEnabled = mode.availability === "enabled";

  return (
    <main
      data-mode={mode.id}
      className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 pb-16 pt-6 sm:pt-10"
    >
      <motion.div initial="hidden" animate="visible" variants={staggerParent}>
        <motion.div variants={fadeUp}>
          <Link
            href="/#modos"
            className="inline-flex items-center gap-2 rounded-full text-xs font-semibold uppercase tracking-[0.18em] text-mist transition-colors duration-300 hover:text-parchment"
          >
            <span aria-hidden="true">←</span>
            Volver a los modos
          </Link>
        </motion.div>

        <motion.section variants={fadeUp} className="mt-10 text-center sm:mt-14">
          <div className="mx-auto flex size-28 items-center justify-center rounded-full border border-white/10 bg-black/25 shadow-[0_0_80px_-25px_var(--mode-accent)] sm:size-32">
            <ModeSigil mode={mode.id} className="mode-sigil size-16 sm:size-20" />
          </div>
          <p className="mode-accent-text mt-7 text-[0.68rem] font-semibold uppercase tracking-[0.26em]">
            {mode.eyebrow}
          </p>
          <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-parchment sm:text-5xl">
            {mode.name}
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-7 text-mist">
            {mode.summary}
          </p>
        </motion.section>

        <motion.section
          variants={fadeUp}
          className="panel relative mx-auto mt-12 max-w-2xl overflow-hidden rounded-[1.75rem] p-7 text-center sm:p-10"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-10 top-0 h-px bg-gradient-to-r from-transparent via-[var(--mode-accent)] to-transparent opacity-70"
          />
          <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-mist/65">
            {isEnabled ? "Módulo en preparación" : "Próximamente"}
          </p>
          <h2 className="mt-4 font-display text-2xl font-semibold text-parchment sm:text-3xl">
            {isEnabled ? "El círculo aún se está trazando." : "Este lenguaje todavía duerme."}
          </h2>
          <p className="mx-auto mt-4 max-w-lg text-sm leading-6 text-mist">{mode.stageNote}</p>

          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link href="/#modos" className="button-primary">
              Explorar los modos
            </Link>
          </div>
        </motion.section>
      </motion.div>
    </main>
  );
}
