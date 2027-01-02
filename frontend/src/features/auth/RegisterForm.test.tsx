import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { RegisterForm } from "@/features/auth/RegisterForm";
import { createQueryClient } from "@/lib/query/client";

const router = vi.hoisted(() => ({
  replace: vi.fn(),
  push: vi.fn(),
  prefetch: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => router,
}));

function jsonResponse(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function renderForm() {
  const queryClient = createQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <RegisterForm />
    </QueryClientProvider>,
  );
}

describe("RegisterForm", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.oraculum.test");
    sessionStorage.clear();
    localStorage.clear();
    router.replace.mockReset();
    router.push.mockReset();
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("registra, inicia sesión y navega a /cuenta", async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(201, { message: "Usuario registrado correctamente" }))
      .mockResolvedValueOnce(
        jsonResponse(200, {
          access_token: "registro-jwt",
          token_type: "bearer",
          expires_in: 900,
        }),
      );
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText("Usuario"), "nuevo_usuario");
    await user.type(screen.getByLabelText("Contraseña"), "una clave larga");
    await user.type(screen.getByLabelText("Repite la contraseña"), "una clave larga");
    await user.click(screen.getByRole("button", { name: "Crear cuenta" }));

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/cuenta"));
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[0][0]).toContain("/api/auth/register");
    expect(fetchMock.mock.calls[1][0]).toContain("/api/auth/login");
    expect(sessionStorage.getItem("oraculum.session")).toContain("registro-jwt");
  });

  it("valida la confirmación de contraseña sin llamar a la API", async () => {
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText("Usuario"), "nuevo_usuario");
    await user.type(screen.getByLabelText("Contraseña"), "una clave larga");
    await user.type(screen.getByLabelText("Repite la contraseña"), "otra distinta");
    await user.click(screen.getByRole("button", { name: "Crear cuenta" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Las contraseñas no coinciden.");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("explica cuando el nombre de usuario ya no está disponible", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(409, { detail: "El usuario no está disponible" }),
    );
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText("Usuario"), "ocupado");
    await user.type(screen.getByLabelText("Contraseña"), "una clave larga");
    await user.type(screen.getByLabelText("Repite la contraseña"), "una clave larga");
    await user.click(screen.getByRole("button", { name: "Crear cuenta" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Ese nombre de usuario no está disponible.",
    );
    expect(router.replace).not.toHaveBeenCalled();
  });
});
