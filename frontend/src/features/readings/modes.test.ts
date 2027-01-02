import { describe, expect, it } from "vitest";

import {
  READING_MODES,
  READING_MODE_IDS,
  getReadingMode,
  getStaticReadingParams,
} from "./modes";

describe("registro de modos de lectura", () => {
  it("expone exactamente los tres modos estáticos previstos", () => {
    expect(READING_MODES.map((mode) => mode.id)).toEqual([...READING_MODE_IDS]);
    expect(getStaticReadingParams()).toEqual([
      { modo: "tarot" },
      { modo: "runas" },
      { modo: "carta-astral" },
    ]);
  });

  it("mantiene tarot como primer modo habilitado y el resto en próxima fase", () => {
    expect(getReadingMode("tarot")?.availability).toBe("enabled");
    expect(getReadingMode("runas")?.availability).toBe("coming-soon");
    expect(getReadingMode("carta-astral")?.availability).toBe("coming-soon");
  });

  it("no resuelve modos desconocidos", () => {
    expect(getReadingMode("numerologia")).toBeUndefined();
    expect(getReadingMode("")).toBeUndefined();
  });
});
