import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ModeCard } from "./ModeCard";
import { READING_MODES } from "./modes";

afterEach(() => {
  cleanup();
});

describe("ModeCard", () => {
  it("enlaza el modo habilitado a su ruta estática", () => {
    render(<ModeCard mode={READING_MODES[0]} index={0} />);

    const link = screen.getByRole("link", { name: "Abrir el módulo de Tarot" });
    expect(link).toHaveAttribute("href", "/lecturas/tarot");
    expect(screen.getByText("Ruta preparada")).toBeInTheDocument();
  });

  it("no ofrece navegación para modos todavía no disponibles", () => {
    render(<ModeCard mode={READING_MODES[1]} index={1} />);

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.getByText("Próximamente")).toBeInTheDocument();
    expect(screen.getByText("Aún no disponible")).toBeInTheDocument();
  });
});
