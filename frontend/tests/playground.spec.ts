import { test, expect } from "@playwright/test";

test("run a preset, inspect a rejection, change the limit and rerun", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Burst traffic/i }).click();
  const submit = page.waitForResponse(
    (r) => r.url().endsWith("/api/tests") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Run test", exact: true }).click();
  const run = await (await submit).json();
  await expect(page.locator(".state")).toHaveText("completed");
  await page.getByLabel("Filter requests").selectOption("rejected");
  await page
    .getByRole("button", { name: /Inspect 429/ })
    .first()
    .click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("retry-after");
  await expect(dialog).toContainText("POST /api/ratelimited/token-bucket");
  await page.keyboard.press("Escape");
  const summary = await (await page.request.get(run.status_url)).json();
  await expect(page.locator(".metrics .rejected")).toHaveText(
    String(summary.metrics.rejected),
  );
  await page.getByLabel("Bucket capacity").fill("4");
  await page.getByLabel("Requests / client").fill("501");
  await expect(page.getByRole("button", { name: "Run again" })).toBeDisabled();
  await page.getByLabel("Requests / client").fill("12");
  await page.waitForTimeout(1050); // Public run-creation cooldown.
  await page.getByRole("button", { name: "Run again" }).click();
  await expect(page.locator(".state")).toHaveText("completed");
  await page.getByText("Run configuration").click();
  await expect(page.locator("details pre")).toContainText('"capacity": 4');
  await expect(page.locator(".metrics strong").first()).toHaveText("12");
  await page.getByRole("button", { name: "Clear results" }).click();
  await expect(page.locator(".state")).toHaveText("Idle");
});

test("resume a paced run, recover polling, cancel and inspect partial records on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: /Rolling window/i }).click();
  await page.waitForTimeout(1100);
  await page.getByRole("button", { name: "Run test", exact: true }).click();
  await expect(page.locator(".state")).toHaveText("running");
  await page.reload();
  await expect(page.getByRole("button", { name: "Cancel run" })).toBeVisible();
  let fail = true;
  await page.route(/\/api\/tests\/[\da-f-]+$/, (route) =>
    fail && route.request().method() === "GET"
      ? route.abort()
      : route.continue(),
  );
  await expect(page.getByText(/Connection interrupted/)).toBeVisible();
  fail = false;
  await expect(page.getByText(/Connection interrupted/)).toHaveCount(0);
  await page.getByRole("button", { name: "Cancel run" }).click();
  await expect(page.locator(".state")).toHaveText("cancelled");
  await expect(
    page.getByRole("button", { name: /Inspect 200/ }).first(),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.body.scrollWidth <= window.innerWidth),
  ).toBe(true);
  await page.getByRole("link", { name: "Algorithms", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Token Bucket" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Architecture", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Measurement and recovery" }),
  ).toBeVisible();
});

test("handle an expired run and a failed catalog request", async ({ page }) => {
  await page.addInitScript(() =>
    sessionStorage.setItem(
      "ratelab-run",
      "00000000-0000-4000-8000-000000000000",
    ),
  );
  await page.route("**/api/scenarios", (route) => route.abort(), { times: 1 });
  await page.goto("/");
  await expect(page.getByText(/catalog is unavailable/)).toBeVisible();
  await page.getByRole("button", { name: "Retry connection" }).click();
  await expect(page.getByRole("button", { name: "Run again" })).toBeVisible();
  await expect(page.locator(".state")).toHaveText("Expired");
  await page.getByRole("button", { name: "Dismiss" }).click();
  await expect(page.locator(".state")).toHaveText("Idle");
});

test("drain multiple pages of real responses and reconcile distribution", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Requests / client").fill("125");
  await page.getByLabel("Request limit", { exact: true }).fill("2");
  await page.waitForTimeout(1100);
  await page.getByRole("button", { name: "Run test", exact: true }).click();
  await expect(page.locator(".state")).toHaveText("completed");
  await expect(page.locator("tbody tr")).toHaveCount(125);
  const rejected = Number(
    await page.locator(".metrics .rejected").textContent(),
  );
  await page.getByLabel("Filter requests").selectOption("rejected");
  await expect(page.locator("tbody tr")).toHaveCount(rejected);
  expect(rejected).toBeGreaterThan(0);
});
