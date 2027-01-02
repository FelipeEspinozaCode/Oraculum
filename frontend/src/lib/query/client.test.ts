import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api/oraculumClient";

import { clearPrivateQueryCache, createQueryClient } from "./client";

describe("createQueryClient", () => {
  it("no reintenta mutaciones automáticamente y no reintenta errores 4xx", () => {
    const client = createQueryClient();
    const retry = client.getDefaultOptions().queries?.retry;

    expect(client.getDefaultOptions().mutations?.retry).toBe(0);
    expect(typeof retry).toBe("function");
    if (typeof retry === "function") {
      expect(retry(0, new ApiError("no autorizado", { status: 401 }))).toBe(false);
      expect(retry(0, new ApiError("prohibido", { status: 403 }))).toBe(false);
      expect(retry(0, new ApiError("límite", { status: 429 }))).toBe(false);
      expect(retry(0, new ApiError("red", { kind: "network" }))).toBe(true);
      expect(retry(1, new ApiError("red", { kind: "network" }))).toBe(false);
    }

    client.clear();
  });

  it("cancela queries y vacía la caché privada", async () => {
    const client = createQueryClient();
    client.setQueryData(["private", "credits", "balance"], { balance: 3 });
    const cancelSpy = vi.spyOn(client, "cancelQueries");

    await clearPrivateQueryCache(client);

    expect(cancelSpy).toHaveBeenCalledTimes(1);
    expect(client.getQueryData(["private", "credits", "balance"])).toBeUndefined();
    expect(client.getQueryCache().getAll()).toHaveLength(0);
  });
});
