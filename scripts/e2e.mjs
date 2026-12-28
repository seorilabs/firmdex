import "./test-rankings.mjs";
import "./test-charts.mjs";
import "./test-peers.mjs";
import { chromium, expect } from "@playwright/test";
const base = "http://127.0.0.1:4123" + (process.env.VITE_PREFIX || "");
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  for (const width of [360, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 850 } });
    const errors = [];
    let adRequests = 0;
    let containers = 0;
    await page.route("https://www.googletagmanager.com/**", (route) => {
      if (route.request().url().endsWith("gtm.js?id=GTM-MZMTZLKQ"))
        containers++;
      return route.fulfill({ contentType: "application/javascript", body: "" });
    });
    await page.route("https://pagead2.googlesyndication.com/**", (route) => {
      adRequests++;
      return route.abort();
    });
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(base + "/");
    expect(containers).toBe(1);
    expect(
      await page.evaluate(() => window.dataLayer[0][2].analytics_storage),
    ).toBe("denied");
    await expect(page.locator("article")).toHaveCount(4);
    const nav = page.locator("header nav");
    const shortcut = nav.getByRole("link", {
      name: "기업 인사이트",
      exact: true,
    });
    async function checkShortcut() {
      const previous = page.url();
      await expect(shortcut).toBeVisible();
      await shortcut.press("Enter");
      await expect(page.locator(".insights .card")).toContainText("만 원");
      await page.goBack();
      await expect(page).toHaveURL(previous);
    }
    await expect(shortcut).toHaveText("기업 인사이트");
    await checkShortcut();
    await page.getByLabel("기업명").fill("삼성전자");
    await page.getByLabel("가입자 규모").selectOption("1000");
    await page.getByLabel("기업명").press("Enter");
    await expect(page.getByLabel("가입자 규모")).toHaveValue("1000");
    const first = page.locator("article").first();
    await expect(first).toContainText("삼성전자");
    await first.locator("a").click();
    await expect(page.locator(".detail")).toContainText("가입자 추이");
    const canonical = page.locator('link[rel="canonical"]');
    const origin = base.replace(
      "http://127.0.0.1:4123",
      "https://firmdex.seorilabs.com",
    );
    await expect(canonical).toHaveAttribute(
      "href",
      page.url().replace(base, origin),
    );
    await expect(page).toHaveTitle(/삼성전자/);
    await checkShortcut();
    await page.getByText("수집", { exact: true }).click();
    await nav.getByRole("link", { name: /내 도감/ }).click();
    await expect(first).toContainText("삼성전자");
    await checkShortcut();
    await expect(first).toContainText("삼성전자");
    for (const size of width === 360 ? [320, 360, 420, 768, 360] : [width]) {
      await page.setViewportSize({ width: size, height: 850 });
      expect(await shortcut.innerText()).toBe(
        size <= 700 ? "인사이트" : "기업 인사이트",
      );
      expect(
        await nav.evaluate(
          (n) =>
            n.scrollWidth <= n.clientWidth &&
            [...n.children].every((a) => a.clientHeight <= 37),
        ),
      ).toBe(true);
    }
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
    await expect(page.locator(".detail")).toHaveCount(2);
    await page.reload();
    await expect(page.locator(".detail")).toHaveCount(2);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.goto(base + "/insights/");
    const insights = page.locator(".insights");
    await expect(insights.locator(".card")).toContainText("만 원");
    await insights.locator("summary").first().click();
    await insights.getByLabel("그래프에서 찾기").fill("삼");
    await expect(insights.locator("table")).toBeVisible();
    await insights
      .locator("table")
      .getByRole("button", { name: "삼성전자", exact: true })
      .press("Enter");
    await expect(insights.locator(".card h3")).toHaveText("삼성전자");
    await insights.getByLabel("인사이트 지표").selectOption("perSales");
    await expect(insights.locator(".lineitem").first()).toContainText("만 원");
    for (const label of ["매출과 수익성", "규모와 보상", "성장과 연봉"]) {
      await insights.getByRole("button", { name: label, exact: true }).click();
      await expect(insights.locator("h2").first()).toHaveText(label);
      await expect(insights.locator(".bubble").first()).toBeVisible();
    }
    await insights.locator(".multi").first().click();
    await expect(insights.locator("table")).toBeVisible();
    await insights.getByRole("button", { name: "전체 보기" }).click();
    await insights.locator(".lineitem").first().click();
    await insights.locator(".card a").click();
    await expect(page.locator(".detail")).toBeVisible();
    const site = await page.locator(".detail h2").innerText();
    await page
      .getByRole("link", { name: "가입자 변화와 추정 연봉 비교" })
      .click();
    await expect(insights.locator("h2").first()).toHaveText("성장과 연봉");
    await expect(insights.locator(".card h3")).toHaveText(site);
    await page.goBack();
    await expect(page.locator(".detail h2")).toHaveText(site);
    await page.goBack();
    await expect(insights.locator("h2").first()).toHaveText("성장과 연봉");
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.goto(base + "/about/");
    await expect(page.locator(".about")).toContainText("고지금액");
    const staticPage = await browser.newPage({ javaScriptEnabled: false });
    await staticPage.goto(base + "/ranking/");
    await expect(staticPage.getByLabel("공시 순서")).toBeDisabled();
    await expect(
      staticPage.getByRole("button", { name: "사업장 순위", exact: true }),
    ).toBeDisabled();
    await staticPage.goto(base + "/explore/");
    await expect(
      staticPage.locator("nav").getByRole("link", { name: "기업 인사이트" }),
    ).toHaveAttribute("href", (process.env.VITE_PREFIX || "") + "/insights/");
    await staticPage.setViewportSize({ width, height: 900 });
    const listed = await (
      await staticPage.request.get(base + "/data/filings.json")
    ).json();
    const filingLinks = staticPage.locator('a[href*="/report/"]');
    const fits = async () =>
      expect(
        await staticPage.evaluate(() => document.documentElement.scrollWidth),
      ).toBe(width);
    await expect(filingLinks).toHaveCount(0);
    await expect(staticPage.locator('a[href="g0/"]')).toBeVisible();
    await expect(staticPage.locator('a[href="r0/"]')).toBeVisible();
    await fits();
    const lists = await staticPage
      .locator('a[href^="c"]')
      .evaluateAll((links) => links.map((a) => [a.href, a.textContent]));
    const found = [];
    for (const [href, label] of lists) {
      await staticPage.goto(href);
      const ids = await filingLinks.evaluateAll((links) =>
        links.map((a) => a.href.split("/").at(-2)),
      );
      expect(label).toContain(" " + ids.length.toLocaleString("ko") + "곳");
      await expect(staticPage.locator("body")).toContainText(
        "DART 사업보고서 기준",
      );
      await fits();
      found.push(...ids);
    }
    expect(found.sort()).toEqual(listed.map((r) => r.id).sort());
    const company = (await filingLinks.last().innerText()).replace(
      / · \d{8}$/,
      "",
    );
    await filingLinks.last().click();
    await expect(staticPage).toHaveURL(/\/report\/\d{8}\/$/);
    await expect(staticPage.locator("h1")).toHaveText(company);
    await staticPage.close();
    await nav.getByRole("link", { name: "기업 순위" }).click();
    await checkShortcut();
    await expect(page.getByLabel("공시 순서")).toBeEnabled();
    const annual = page.locator(".annual .result");
    await expect(annual.first()).toContainText("직원");
    await page.getByLabel("공시 순서").selectOption("asc");
    await expect(page).toHaveURL(/order=asc/);
    await page.getByLabel("공시 순서").selectOption("desc");
    await page
      .getByRole("button", { name: "사업장 순위", exact: true })
      .click();
    await expect(page.locator(".tiles button")).toHaveCount(16);
    await page.getByLabel("가입자 규모").selectOption("1000");
    const ranked = page.locator(".ranks .result");
    for (let i = 20; i < 100; i += 20) {
      await expect(ranked).toHaveCount(i);
      await page.locator(".more button").click();
    }
    await expect(ranked).toHaveCount(100);
    expect(
      new Set(await ranked.evaluateAll((nodes) => nodes.map((a) => a.href)))
        .size,
    ).toBe(100);
    await expect(page.locator(".more")).not.toContainText("NaN");
    await ranked.last().click();
    await expect(page.locator(".detail")).toBeVisible();
    await page.goBack();
    await expect(ranked).toHaveCount(100);
    await expect(page.getByLabel("가입자 규모")).toHaveValue("1000");
    await page.getByLabel("가입자 규모").selectOption("0");
    await expect(page.locator(".result").first()).toContainText("만원");
    await page.getByLabel("사업장 순서").selectOption("asc");
    await expect(page.locator(".distribution li")).toHaveCount(8);
    await page.getByLabel("비교 대상").selectOption("region");
    await page.locator(".comparison button").first().click();
    await expect(page.getByLabel("탐험 지역")).not.toHaveValue("");
    await page.getByRole("button", { name: "가입자 수", exact: true }).click();
    await page.getByRole("button", { name: "경기", exact: true }).click();
    await expect(page.locator(".result").first()).toContainText("명");
    await page.getByRole("button", { name: "가입자 증가율" }).click();
    await expect(page.locator(".result").first()).toContainText("%");
    await page.getByRole("button", { name: "추정 평균 연봉" }).click();
    await expect(page.locator(".result").first()).toContainText("만원");
    await page.getByLabel("순위 업종").selectOption({ label: "제조" });
    await page.locator(".map a").click();
    await expect(page.getByLabel("업종")).toHaveValue("5");
    await expect(page.locator("article").first()).toContainText("경기도");
    for (const order of ["asc", "desc"]) {
      await page.getByLabel("사업장 정렬").selectOption(order);
      await expect(page).toHaveURL(new RegExp("sort=" + order));
      await expect(page.locator("article")).toHaveCount(24);
      await page.getByRole("button", { name: "더 보기" }).click();
      await expect(page.locator("article")).toHaveCount(48);
      const values = await page
        .locator("article")
        .evaluateAll((cards) =>
          cards.map((card) =>
            Number(
              card.innerText.match(/([0-9,]+)만원/)[1].replaceAll(",", ""),
            ),
          ),
        );
      expect(values).toEqual(
        [...values].sort((a, b) => (order === "asc" ? a - b : b - a)),
      );
    }
    await page.goto(base + "/search/?q=네이버");
    await page.locator(".firms a").first().click();
    await expect(page.locator(".about")).toContainText("14,600만원");
    await expect(page.locator(".about")).toContainText("연결 재무제표");
    const report = page.url();
    expect(report).toMatch(/\/report\/\d{8}\/$/);
    const id = report.split("/").at(-2);
    await expect(canonical).toHaveAttribute(
      "href",
      origin + "/report/" + id + "/",
    );
    await page.goto(base + "/report/?id=" + id);
    await expect(page.locator(".about")).toContainText("14,600만원");
    await expect(canonical).toHaveAttribute(
      "href",
      origin + "/report/" + id + "/",
    );
    for (const path of [
      "report/?id=bad",
      "company/?id=bad",
      "search/?q=abc",
      "compare/",
      "collection/",
    ]) {
      await page.goto(base + "/" + path);
      if (path === "collection/") await expect(first).toContainText("삼성전자");
      await expect(page.locator('meta[name="robots"]')).toHaveAttribute(
        "content",
        "noindex",
      );
      await expect(canonical).toHaveCount(0);
      await expect(
        page.locator('script[type="application/ld+json"]'),
      ).toHaveCount(0);
    }
    await page.goto(base + "/");
    await expect(
      page.locator('script[type="application/ld+json"]'),
    ).toHaveCount(1);
    await expect(canonical).toHaveAttribute("href", origin + "/");
    const filings = await (
      await page.request.get(base + "/data/filings.json")
    ).json();
    const fresh = filings.find((r) => r.id === "00164742");
    if (fresh) {
      await page.goto(base + "/search/?q=" + encodeURIComponent(fresh.name));
      await page.locator('.firms a[href$="/report/00164742/"]').click();
      await expect(page.locator("h1")).toHaveText(fresh.name);
      await expect(page.locator(".about")).toContainText("연간 급여 총액");
      await expect(
        page.locator('.about a[href*="dart.fss.or.kr"]'),
      ).toHaveAttribute("href", new RegExp(fresh.receipt + "$"));
    }
    for (const year of new Set(filings.map((r) => r.year))) {
      const group = filings.filter((r) => r.year === year);
      const compared = group.length >= 30;
      const target = group.reduce((a, b) => (b.salary < a.salary ? b : a));
      await page.goto(base + "/report/" + target.id + "/");
      await expect(page).toHaveTitle(new RegExp(year + "년 공시 · 기업도감$"));
      await expect(page.locator(".about table")).toHaveCount(compared ? 1 : 0);
      if (compared) {
        const rank = 1 + group.filter((r) => r.salary > target.salary).length;
        const row = page.locator(".about tbody tr");
        await expect(row).toHaveCount(3);
        await expect(row.first()).toContainText(
          (target.salary * 100).toLocaleString("ko") + "만원",
        );
        await expect(row.first()).toContainText(
          rank.toLocaleString("ko") + "위",
        );
        await expect(page.locator('meta[name="description"]')).toHaveAttribute(
          "content",
          new RegExp("급여 " + rank.toLocaleString("ko") + "위"),
        );
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth),
        ).toBe(width);
        const similar = page.locator(".about li a").first();
        const name = await similar.innerText();
        await similar.click();
        await expect(page.locator("h1")).toHaveText(name);
        await page.goBack();
      }
      await expect(page.locator("h1")).toHaveText(target.name);
      const report = page.url();
      await page.getByRole("link", { name: "근속과 연봉 비교" }).click();
      await expect(insights.locator(".card h3")).toHaveText(target.name);
      await expect(insights.locator(".card")).toContainText(
        (target.salary * 100).toLocaleString("ko"),
      );
      await page.goBack();
      await expect(page).toHaveURL(report);
      // Addresses shared before the fragment links keep working.
      for (const anchor of ["", "#top"]) {
        await page.goto(base + "/insights/");
        await page.goto(
          base + "/insights/?id=" + target.id + "&year=" + target.year + anchor,
        );
        await expect(insights.locator(".card h3")).toHaveText(target.name);
      }
      await expect(canonical).toHaveAttribute("href", origin + "/insights/");
    }
    expect(adRequests).toBe(0);
    expect(errors).toEqual([]);
    await page.close();
  }
} finally {
  await browser.close();
}
