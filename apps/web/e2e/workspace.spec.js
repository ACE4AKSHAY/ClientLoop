import { test, expect } from "@playwright/test";
test("register, submit and inspect client history", async ({ page }) => {
  const uid = Date.now().toString();
  const client = "Test Studio " + uid;
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await page.goto("/");
  await page.getByLabel("Local demo password").fill(process.env.LOCAL_PASSWORD);
  await page.getByRole("button", { name: "Open workspace" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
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
    "The dashboard loads slowly during checkout. Order totals take 12 seconds to appear.";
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
  await page.getByText("Client profile").click();
  await expect(
    page.getByText("The dashboard loads slowly during checkout", {
      exact: true,
    }),
  ).toBeVisible();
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
    "**/api/v1/projects",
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
