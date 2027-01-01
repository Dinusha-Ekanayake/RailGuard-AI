import { expect, test, type Page } from "@playwright/test";

// Every page loads its data from the API without an error box, and the main actions work
// end to end: filters, alert acknowledge and resolve, evidence links, the simulator replay
// and a new simulator run. All data is synthetic demo data (data_label "synthetic").

const pages = [
  { path: "/", heading: "Operations overview" },
  { path: "/equipment", heading: "Equipment monitoring" },
  { path: "/track", heading: "Track intelligence" },
  { path: "/incidents", heading: "Historical incidents" },
  { path: "/simulator", heading: "Collision-risk simulator" },
  { path: "/alerts", heading: "Alert investigation" },
  { path: "/models", heading: "Model intelligence" },
];

async function expectNoApiError(page: Page) {
  await expect(page.getByText("Could not reach the API")).toHaveCount(0);
}

test.describe("every page loads", () => {
  for (const { path, heading } of pages) {
    test(`${path} shows its data`, async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", (err) => errors.push(err.message));
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      await expect(page.getByRole("note")).toContainText(/research prototype/i);
      await page.waitForLoadState("networkidle");
      await expectNoApiError(page);
      expect(errors).toEqual([]);
    });
  }
});

test("navigation reaches every page", async ({ page }) => {
  await page.goto("/");
  for (const { path, heading } of pages.slice(1)) {
    await page.getByRole("navigation").getByRole("link", { name: heading, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  }
});

test("overview shows counts and links to the alert list", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Open alerts")).toBeVisible();
  await expect(page.getByText("Synthetic").first()).toBeVisible();
  await page.getByRole("link", { name: "Investigate all alerts" }).click();
  await expect(page).toHaveURL(/\/alerts$/);
});

test("equipment detail draws readings and switches signal", async ({ page }) => {
  await page.goto("/equipment");
  await page.locator('a[href^="/equipment/"]').first().click();
  await expect(page.getByRole("img", { name: /over time/ })).toBeVisible();
  const select = page.getByLabel(/Signal/);
  const options = await select.locator("option").allTextContents();
  if (options.length > 1) {
    const readings = page.waitForResponse((r) => r.url().includes("/readings") && r.ok());
    await select.selectOption({ label: options[1]! });
    await readings;
    await expect(page.getByRole("img", { name: /over time/ })).toBeVisible();
  }
  await expectNoApiError(page);
});

test("track page filters by location confidence", async ({ page }) => {
  await page.goto("/track");
  await expect(page.getByText("Anomaly episodes")).toBeVisible();
  await expect(page.getByRole("img", { name: "Score against threshold along the route" })).toBeVisible();
  const box = page.getByRole("group", { name: "Location confidence filter" }).getByRole("checkbox").first();
  const reload = page.waitForResponse((r) => r.url().includes("/api/track/anomalies") && r.ok());
  await box.click();
  await reload;
  await expectNoApiError(page);
});

test("incident page filters by state", async ({ page }) => {
  await page.goto("/incidents");
  await expect(page.getByText("Accidents by year")).toBeVisible();
  const reload = page.waitForResponse((r) => r.url().includes("state=TX") && r.ok());
  await page.getByLabel("State").fill("TX");
  await reload;
  await expectNoApiError(page);
});

test("alerts can be filtered, acknowledged and resolved", async ({ page }) => {
  await page.goto("/alerts");
  await expect(page.getByRole("button", { name: "Acknowledge" }).first()).toBeVisible();

  // Show every status so the row stays in the list after each action.
  const all = page.waitForResponse((r) => r.url().includes("/api/alerts?") && !r.url().includes("status=") && r.ok());
  await page.getByLabel("Status").selectOption("");
  await all;

  const ack = page.waitForResponse((r) => r.url().endsWith("/acknowledge") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Acknowledge" }).first().click();
  const acked = await ack;
  expect(acked.status()).toBe(200);
  const { id } = (await acked.json()) as { id: number };
  const row = page.locator("tr", { has: page.getByRole("link", { name: `Evidence for alert ${id}`, exact: true }) });
  await expect(row.getByRole("button", { name: "Acknowledge" })).toHaveCount(0);
  await expect(row).toContainText("acknowledged");

  const res = page.waitForResponse((r) => r.url().endsWith(`/alerts/${id}/resolve`) && r.request().method() === "POST");
  await row.getByRole("button", { name: "Resolve" }).click();
  expect((await res).status()).toBe(200);
  await expect(row.getByRole("button", { name: "Resolve" })).toHaveCount(0);
  await expect(row).toContainText("resolved");

  const filtered = page.waitForResponse((r) => r.url().includes("severity=critical") && r.ok());
  await page.getByLabel("Severity").selectOption("critical");
  await filtered;
  await expectNoApiError(page);
});

test("every evidence link opens a page without errors", async ({ page }) => {
  await page.goto("/alerts");
  const links = page.getByRole("link", { name: /Evidence for alert/ });
  await expect(links.first()).toBeVisible();
  const hrefs = [...new Set(await links.evaluateAll((els) => els.map((e) => e.getAttribute("href")!)))];
  const kinds = new Set(hrefs.map((h) => h.split(/[?#/]/)[1]));
  expect([...kinds].sort()).toEqual(["equipment", "simulator", "track"]);
  for (const kind of kinds) {
    const href = hrefs.find((h) => h.split(/[?#/]/)[1] === kind)!;
    await page.goto(href);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectNoApiError(page);
  }
});

test("simulator replays a stored run and starts a new one", async ({ page }) => {
  await page.goto("/simulator");
  await page.getByLabel(/Scenario/).selectOption("S03");
  const slider = page.getByLabel("Simulation time");
  await expect(slider).toBeVisible();
  await expect(page.getByText("t = 0 s")).toBeVisible();

  await page.getByRole("button", { name: "Play" }).click();
  await expect(page.getByText(/t = [1-9]\d* s/)).toBeVisible({ timeout: 10_000 });
  await page.getByRole("button", { name: "Pause" }).click();

  const max = await slider.getAttribute("max");
  await slider.fill(max!);
  await expect(page.getByText("Simulated rule conflicts so far")).toBeVisible();
  await expect(page.locator('[data-testid^="train-"]').first()).toBeVisible();

  const run = page.waitForResponse((r) => r.url().endsWith("/run") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Run scenario" }).click();
  expect((await run).status()).toBe(201);
  await expectNoApiError(page);
});

test("model page shows limitations and score distributions", async ({ page }) => {
  await page.goto("/models");
  await expect(page.getByText("Limitations:").first()).toBeVisible();
  await expect(page.getByText("Score distribution").first()).toBeVisible();
  await expectNoApiError(page);
});
