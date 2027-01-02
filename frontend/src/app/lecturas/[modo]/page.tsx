import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ReadingModeStage } from "@/features/readings/ReadingModeStage";
import { getReadingMode, getStaticReadingParams } from "@/features/readings/modes";

type ReadingModePageProps = {
  params: Promise<{ modo: string }>;
};

export const dynamicParams = false;

export function generateStaticParams() {
  return getStaticReadingParams();
}

export async function generateMetadata({ params }: ReadingModePageProps): Promise<Metadata> {
  const { modo } = await params;
  const mode = getReadingMode(modo);

  if (!mode) {
    return { title: "Modo no encontrado" };
  }

  return {
    title: mode.name,
    description: mode.summary,
  };
}

export default async function ReadingModePage({ params }: ReadingModePageProps) {
  const { modo } = await params;
  const mode = getReadingMode(modo);

  if (!mode) {
    notFound();
  }

  return <ReadingModeStage mode={mode} />;
}
