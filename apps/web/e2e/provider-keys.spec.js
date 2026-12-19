import { test, expect } from "@playwright/test";

test("workspace admin manages keys without showing them again", async ({
  page,
}) => {
  const state = {
    editable: true,
    storage_ready: true,
    ai: "groq",
    ai_source: "missing",
    memory_source: "missing",
    models: {
      groq: "openai/gpt-oss-120b",
      openai: "gpt-4o-mini",
      openrouter: "openai/gpt-4o-mini",
    },
  };
  const writes = [];
  await page.route("**/api/v1/workspace", (route) =>
    route.fulfill({
      json: {
        me: { name: "Test", role: "admin" },
        clients: [],
        tickets: [],
        feedback: [],
        promises: [],
        "agent-runs": [],
        settings: {
          name: "Studio",
          auth: "supabase",
          providers: state,
          memory: "hindsight",
          hindsight_configured: state.memory_source === "workspace",
          model: state.models[state.ai],
        },
      },
    }),
  );
  await page.route("**/api/v1/integrations/github/status", (route) =>
    route.fulfill({ json: { allowed: null, connection: null } }),
  );
  await page.route("**/api/v1/integrations/keys/*", (route) => {
    const req = route.request();
    const slot = new URL(req.url()).pathname.split("/").pop();
    const save = req.method() === "PUT";
    const body = save ? req.postDataJSON() : {};
    writes.push([slot, req.method(), body.provider]);
    if (save && slot === "ai") state.ai = body.provider;
    state[slot + "_source"] = save ? "workspace" : "missing";
    return route.fulfill({ json: { ok: true } });
  });
  await page.goto("/");
  await page.getByLabel("Local demo password").fill(process.env.LOCAL_PASSWORD);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await page.getByRole("link", { name: "Manage API keys" }).click();
  await page.getByLabel("AI provider").selectOption("openai");
  const input = page.getByLabel("OpenAI API key");
  await expect(input).toHaveAttribute("type", "password");
  await input.fill("fixture-credential-one");
  await page.getByRole("button", { name: "Save OpenAI key" }).click();
  await expect(page.getByText("OpenAI saved", { exact: true })).toBeVisible();
  await expect(input).toHaveValue("");
  await input.fill("fixture-credential-two");
  await page.getByRole("button", { name: "Replace OpenAI key" }).click();
  await expect(input).toHaveValue("");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByLabel("Hindsight API key").fill("fixture-credential-three");
  await page.getByRole("button", { name: "Save Hindsight key" }).click();
  await expect(
    page.getByText("Hindsight saved", { exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Hindsight API key")).toHaveValue("");
  await expect(input).toHaveValue("");
  expect(
    await page.evaluate(() =>
      JSON.stringify([localStorage, sessionStorage]).includes(
        "fixture-credential",
      ),
    ),
  ).toBe(false);
  expect(page.url()).not.toContain("fixture-credential");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Remove OpenAI key" }).click();
  await expect(
    page.getByRole("button", { name: "Save OpenAI key" }),
  ).toBeVisible();
  expect(writes).toEqual([
    ["ai", "PUT", "openai"],
    ["ai", "PUT", "openai"],
    ["memory", "PUT", "hindsight"],
    ["ai", "DELETE", undefined],
  ]);
});
