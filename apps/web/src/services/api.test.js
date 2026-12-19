import { afterEach, expect, it, vi } from "vitest";
import { createClient } from "@supabase/supabase-js";
import { start } from "./api";

vi.mock("@supabase/supabase-js", () => ({ createClient: vi.fn() }));
afterEach(() => vi.unstubAllGlobals());

it("reuses the auth client and reads the current session on each demo exit", async () => {
  const getSession = vi
    .fn()
    .mockResolvedValueOnce({ data: { session: null } })
    .mockResolvedValueOnce({ data: { session: {} } })
    .mockResolvedValueOnce({ data: { session: null } });
  createClient.mockReturnValue({ auth: { getSession } });
  vi.stubGlobal("location", new URL("http://127.0.0.1:5173/"));
  vi.stubGlobal("sessionStorage", { getItem: () => null, removeItem: () => {} });
  vi.stubGlobal("fetch", async () =>
    Response.json({
      mode: "local",
      url: "https://example.test",
      key: "test-key",
      github_signup: true,
    }),
  );

  expect((await start()).authenticated).toBe(false);
  expect((await start()).openWorkspace).toBe(true);
  expect((await start()).authenticated).toBe(false);
  expect(createClient).toHaveBeenCalledTimes(1);
});
