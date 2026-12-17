import { test, expect } from "@playwright/test";
test("register, submit and inspect client history", async ({ page }) => {
  const uid = Date.now().toString();
  const client = "Test Studio " + uid;
  const errors = [];
  const loads = [];
  page.on("request", (req) => {
    const path = new URL(req.url()).pathname;
    if (
      path.startsWith("/api/v1/") &&
      path !== "/api/v1/config" &&
      req.method() === "GET"
    )
      loads.push(path);
  });
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.goto("/");
  await page.getByLabel("Local demo password").fill(process.env.LOCAL_PASSWORD);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  expect(loads).toEqual(["/api/v1/workspace"]);
  await page.locator("nav").getByText("Clients").click();
  await page.getByLabel("Client name").fill(client);
  await page.getByLabel("Industry").fill("Retail");
  await page.getByRole("button", { name: "Create client" }).click();
  await expect(page.getByRole("heading", { name: client })).toBeVisible();
  await page.getByLabel("Project name").fill("Dashboard " + uid);
  await page.getByRole("button", { name: "Create project" }).click();
  await expect(
    page.getByText("Dashboard " + uid, { exact: true }),
  ).toBeVisible();
  await page.locator("nav").getByText("Developers").click();
  await page
    .getByRole("textbox", { name: "Name", exact: true })
    .fill("Test developer " + uid);
  await page.getByLabel("Skills, separated by commas").fill("dashboard, SQL");
  await page
    .getByRole("combobox", { name: "Project" })
    .selectOption({ label: "Dashboard " + uid });
  await page.getByRole("button", { name: "Add developer" }).click();
  await page.getByRole("link", { name: "Test developer " + uid }).click();
  await expect(page.getByText("Dashboard " + uid)).toBeVisible();
  await page.locator("nav").getByText("Feedback inbox").click();
  await page.getByText("New feedback").click();
  await page
    .getByRole("combobox", { name: "Client" })
    .selectOption({ label: client });
  await page
    .getByRole("combobox", { name: "Project" })
    .selectOption({ label: "Dashboard " + uid });
  await page
    .getByRole("combobox", { name: "Source", exact: true })
    .selectOption("synthetic");
  const original =
    "The dashboard loads slowly during checkout. Order totals take 12 seconds to appear. We require totals within two seconds.";
  await page.getByLabel("Original feedback").fill(original);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Save feedback" }).click();
  await expect(page.getByText(original)).toBeVisible();
  if (process.env.LOOP_LIVE === "1") {
    await page.getByRole("button", { name: "Analyze feedback" }).click();
    await expect(page.getByText("Execution trace")).toBeVisible({
      timeout: 65000,
    });
    await page.getByText("Review ticket 1").click();
    await expect(page.getByText("Issue preview")).toBeVisible();
    await page.getByRole("link", { name: "Source", exact: true }).click();
  }
  const quote = "We require totals within two seconds.";
  await page.getByText("Save a client note from this report").click();
  await page.getByLabel("Category").selectOption("requirement");
  await page.getByLabel("Exact quote from the message").fill(quote);
  await page.getByLabel("I checked the quote").check();
  await page.getByRole("button", { name: "Save note" }).click();
  await expect(page.getByLabel("Exact quote from the message")).toHaveValue("");
  await page.getByText("Client profile").click();
  await expect(
    page.getByText("The dashboard loads slowly during checkout", {
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Memory on", exact: true }).click();
  await page.getByRole("button", { name: "Sync pending" }).click();
  await expect(page.getByText(/saved · 0 failed/)).toBeVisible();
  await page
    .getByRole("combobox", { name: "Project" })
    .selectOption({ label: "Dashboard " + uid });
  const query = page.getByLabel("Question");
  await query.fill("totals within two seconds");
  await page.getByRole("button", { name: "Retrieve evidence" }).click();
  await expect(
    page.getByRole("link", { name: quote, exact: true }),
  ).toBeVisible();
  await query.fill("delivery");
  await expect(
    page.getByRole("heading", { name: "Retrieved evidence" }),
  ).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByLabel("Open navigation").click();
  await page.getByText("Feedback inbox", { exact: true }).click();
  await page.getByLabel("Search feedback").fill(uid);
  await expect(page.locator("tbody tr")).toHaveCount(1);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  expect(errors).toEqual([]);
});

test("a successful edit survives a failed refresh", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Local demo password").fill(process.env.LOCAL_PASSWORD);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await page.locator("nav").getByText("Developers").click();
  await page.locator("main a[href^='/developers/']").first().click();
  await page.getByText("Update availability").click();
  const input = page.getByLabel("Other active tasks");
  const next = (Number(await input.inputValue()) + 1) % 10;
  await input.fill(String(next));
  await page.route(
    "**/api/v1/workspace",
    (route) =>
      route.fulfill({ status: 503, json: { detail: "Refresh unavailable" } }),
    { times: 1 },
  );
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Refresh unavailable");
  await expect(input).toHaveValue(String(next));
  await page.reload();
  await page.getByText("Update availability").click();
  await expect(input).toHaveValue(String(next));
});

test("inspect a saved comparison and its source at mobile width", async ({
  page,
}) => {
  let loads = 0;
  page.on("request", (req) => {
    if (new URL(req.url()).pathname === "/api/v1/workspace") loads++;
  });
  await page.setViewportSize({ width: 390, height: 844 });
  const off = {
    developers: [],
    ticket: {
      title: "Order history",
      body: "## Problem\n\n<em>Keep source text</em>",
    },
    issue: {},
    recurrence: { kind: "new", score: 0, feedback_ids: [], resolution_ids: [] },
    priority: { level: "medium", reason: "Initial report" },
  };
  const on = {
    ...off,
    recurrence: {
      kind: "possible regression",
      score: 0.9,
      feedback_ids: ["first"],
      resolution_ids: ["fix"],
    },
    priority: { level: "high", reason: "Earlier verified fix" },
  };
  await page.route("**/api/v1/agent-runs/fixture", (route) =>
    route.fulfill({
      json: {
        id: "fixture",
        completed_at: "2026-12-17T09:00:00Z",
        execution_status: "complete",
        memory_mode: true,
        experiment: true,
        events: [],
        result: {
          decisions: [on],
          off: { decisions: [off], latency_ms: 12 },
          ticket_ids: [],
          provider: "local",
          timeline_checked: true,
          evidence: [
            {
              id: "fix",
              category: "resolution",
              feedback_id: "first",
              metadata: { ticket_id: "previous", issue_number: 2 },
              content: "Verified order query",
            },
          ],
        },
      },
    }),
  );
  await page.goto("/activity/fixture");
  await page.getByLabel("Local demo password").fill(process.env.LOCAL_PASSWORD);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await expect(page.getByText("Memory off", { exact: true })).toBeVisible();
  await page.getByText("Draft preview").last().click();
  await expect(
    page.getByText("<em>Keep source text</em>", { exact: true }).last(),
  ).toBeVisible();
  await page.getByRole("link", { name: /1 matching report/ }).click();
  await expect(page.getByText("Verified order query")).toBeInViewport();
  await expect(page.getByRole("link", { name: /Issue #2/ })).toHaveAttribute(
    "href",
    "/tickets/previous",
  );
  expect(loads).toBe(2); // Sign-in and one refresh on completed run, even without polling.
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});

test("GitHub PKCE returns to the requested comparison and retains local access", async ({
  page,
}) => {
  await page.route("**/api/v1/config", (route) =>
    route.fulfill({
      json: {
        mode: "local",
        url: "https://clientloop.example.test",
        key: "sb_publishable_example",
      },
    }),
  );
  await page.route("https://clientloop.example.test/**", (route) =>
    route.fulfill({
      contentType: "text/html",
      body: "Sign-in request received",
    }),
  );
  await page.route("https://clientloop.example.test/auth/v1/token**", (route) =>
    route.fulfill({
      json: {
        access_token: "test-access",
        refresh_token: "test-refresh",
        expires_in: 3600,
        token_type: "bearer",
        user: { id: "fixture" },
      },
    }),
  );
  await page.route("**/api/v1/workspace", (route) =>
    route.fulfill({
      json: {
        me: { name: "Test" },
        clients: [],
        tickets: [],
        feedback: [],
        promises: [],
        "agent-runs": [],
      },
    }),
  );
  await page.route("**/api/v1/agent-runs/fixture", (route) =>
    route.fulfill({
      json: {
        id: "fixture",
        experiment: true,
        events: [],
        completed_at: "2026-12-17T09:00:00Z",
      },
    }),
  );
  await page.goto("/activity/fixture?discard=1#discard");
  await expect(page.getByLabel("Local demo password")).toBeVisible();
  await page.getByRole("button", { name: "Continue with GitHub" }).click();
  await page.waitForURL("https://clientloop.example.test/**");
  const url = new URL(page.url());
  expect(url.pathname).toBe("/auth/v1/authorize");
  expect(url.searchParams.get("provider")).toBe("github");
  expect(url.searchParams.get("code_challenge_method")?.toLowerCase()).toBe(
    "s256",
  );
  expect(url.searchParams.get("redirect_to")).toBe("http://127.0.0.1:5174/");
  await page.goto("/?code=test-code");
  await expect(page).toHaveURL("http://127.0.0.1:5174/activity/fixture");
  await expect(
    page.getByRole("heading", { name: "Memory comparison" }),
  ).toBeVisible();
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
});
