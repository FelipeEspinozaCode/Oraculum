export const READING_MODE_IDS = ["tarot", "runas", "carta-astral"] as const;

export type ReadingModeId = (typeof READING_MODE_IDS)[number];

export type ReadingModeAvailability = "enabled" | "coming-soon";

export type ReadingMode = {
  id: ReadingModeId;
  name: string;
  eyebrow: string;
  summary: string;
  availability: ReadingModeAvailability;
  /** Explicación honesta del estado del módulo mientras no hay lectura real. */
  stageNote: string;
};

export const READING_MODES: readonly ReadingMode[] = [
  {
    id: "tarot",
    name: "Tarot",
    eyebrow: "Arcanos mayores",
    summary:
      "Una tirada para poner nombre a lo que pesa, a lo que se mueve y a lo que todavía no te atreves a decir.",
    availability: "enabled",
    stageNote:
      "El círculo está preparado, pero las cartas todavía no se han consagrado. Este modo se abrirá cuando la lectura real esté conectada; no mostraremos una tirada simulada.",
  },
  {
    id: "runas",
    name: "Runas",
    eyebrow: "Piedras y glifos",
    summary:
      "Un alfabeto antiguo para leer el pulso de una decisión: lo que sostiene, lo que advierte y lo que pide movimiento.",
    availability: "coming-soon",
    stageNote:
      "Las runas aún no tienen un lenguaje real dentro del oráculo. Se habilitarán cuando podamos ofrecer una tirada auténtica y no una simulación.",
  },
  {
    id: "carta-astral",
    name: "Carta astral",
    eyebrow: "Cielo natal",
    summary:
      "Una rueda de planetas, casas y aspectos para mirar tu mapa completo y las tensiones que te acompañan desde el origen.",
    availability: "coming-soon",
    stageNote:
      "La rueda necesita posiciones astronómicas reales. Se habilitará cuando el cálculo de planetas, casas y aspectos esté disponible en el backend.",
  },
];

export function getReadingMode(id: string): ReadingMode | undefined {
  return READING_MODES.find((mode) => mode.id === id);
}

export function getStaticReadingParams(): Array<{ modo: ReadingModeId }> {
  return READING_MODES.map((mode) => ({ modo: mode.id }));
}
