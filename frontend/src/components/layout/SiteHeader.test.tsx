import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getAccessToken, saveSession } from "@/lib/auth/session";
import { createQueryClient } from "@/lib/query/client";

import { SiteHeader } from "./SiteHeader";

const router = vi.hoisted(() => ({
  replace: vi.fn(),
  push: vi.fn(),
  prefetch: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => router,
}));

function renderHeader() {
  const queryClient = createQueryClient();
  const result = render(
    <QueryClientProvider client={queryClient}>
      <SiteHeader />
    </QueryClientProvider>,
  );
  return { queryClient, ...result };
}

describe("SiteHeader", () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    router.replace.mockReset();
    router.push.mockReset();
  });

  afterEach(() => {
    cleanup();
    sessionStorage.clear();
  });

  it("muestra entrar y crear cuenta cuando no hay sesión", () => {
    renderHeader();

    expect(screen.getByRole("link", { name: "Entrar" })).toHaveAttribute("href", "/login");
    expect(screen.getByRole("link", { name: "Crear cuenta" })).toHaveAttribute(
      "href",
      "/registro",
    );
    expect(screen.queryByRole("link", { name: "Mi cuenta" })).not.toBeInTheDocument();
  });

  it("muestra mi cuenta y salir con sesión y limpia al cerrar", async () => {
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });
    const user = userEvent.setup();
    const { queryClient } = renderHeader();
    queryClient.setQueryData(["private", "auth", "me"], { username: "ada" });

    expect(screen.getByRole("link", { name: "Mi cuenta" })).toHaveAttribute("href", "/cuenta");
    expect(screen.queryByRole("link", { name: "Entrar" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Salir" }));

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/"));
    expect(getAccessToken()).toBeNull();
    expect(queryClient.getQueryData(["private", "auth", "me"])).toBeUndefined();
  });
});
