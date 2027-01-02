import { describe, expect, it } from "vitest";

import { createQueryClient } from "./client";

describe("createQueryClient", () => {
  it("no reintenta mutaciones automáticamente", () => {
    const client = createQueryClient();

    expect(client.getDefaultOptions().mutations?.retry).toBe(0);
    expect(client.getDefaultOptions().queries?.retry).toBe(1);

    client.clear();
  });
});
