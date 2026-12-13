import { chromium, expect } from "@playwright/test";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  const page = await browser.newPage();
  let requests = 0;
  await page.route("**/*", (route) => {
    const host = new URL(route.request().url()).hostname;
    if (host === "127.0.0.1") return route.continue();
    if (host === "pagead2.googlesyndication.com") {
      requests++;
      return route.fulfill({
        contentType: "application/javascript",
        body: "window.adsbygoogle=[]",
      });
    }
    return route.abort();
  });
  await page.goto("http://127.0.0.1:4124/");
  await page.locator("article a").first().click();
  await page.getByText("거부", { exact: true }).click();
  await page.reload();
  await page.getByText("광고 설정 변경").click();
  expect(requests).toBe(0);
  await page.getByText("광고 동의", { exact: true }).click();
  await expect
    .poll(() => page.evaluate(() => window.adsbygoogle?.length))
    .toBe(1);
  await page.getByText("광고 동의 철회").click();
  await expect(page.getByText("광고 설정 변경")).toBeVisible();
  await page.reload();
  await expect(page.getByText("광고 설정 변경")).toBeVisible();
  expect(requests).toBe(1);
} finally {
  await browser.close();
}
