import { chromium, expect } from "@playwright/test";
const base = "http://127.0.0.1:4123" + (process.env.VITE_PREFIX || "");
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  for (const width of [360, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 850 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(base + "/");
    await expect(page.locator("article")).toHaveCount(4);
    await page.getByLabel("기업명").fill("삼성전자");
    await page.getByLabel("가입자 규모").selectOption("1000");
    await page.getByLabel("기업명").press("Enter");
    await expect(page.getByLabel("가입자 규모")).toHaveValue("1000");
    const first = page.locator("article").first();
    await expect(first).toContainText("삼성전자");
    await first.locator("a").click();
    await expect(page.locator(".detail")).toContainText("가입자 추이");
    await page.getByText("수집", { exact: true }).click();
    await page.goto(base + "/collection/");
    await page.reload();
    await expect(first).toContainText("삼성전자");
    await page.goto(base + "/");
    for (const i of [0, 1])
      await page
        .locator("article")
        .nth(i)
        .getByText("비교", { exact: true })
        .click();
    await page.locator("aside a").click();
    await page.reload();
    await expect(page.locator(".detail")).toHaveCount(2);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.goto(base + "/about/");
    await expect(page.locator(".about")).toContainText("고지금액");
    expect(errors).toEqual([]);
    await page.close();
  }
} finally {
  await browser.close();
}
