import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, test, tile } from "./helpers";

const PAGES = [
  { path: "/", heading: "監看牆" },
  { path: "/devices", heading: "裝置管理" },
];

const title = (page: Page, name: string) => page.getByRole("heading", { level: 1, name });

for (const { path, heading } of PAGES) {
  test(`${heading}：載入中、空資料、失敗後重試、斷線後恢復`, async ({ page }) => {
    let mode: "slow" | "empty" | "html" | "down" | "real" = "slow";
    let release = () => {};
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    await page.route(/\/api\/devices$/, async (route) => {
      if (mode === "slow") await gate;
      if (mode === "empty") return route.fulfill({ json: [] });
      if (mode === "html") return route.fulfill({ status: 502, contentType: "text/html", body: "<h1>Bad Gateway</h1>" });
      if (mode === "down") return route.abort();
      return route.continue();
    });

    await page.goto(path);
    await expect(page.getByText("正在載入攝影機")).toBeVisible();
    mode = "empty";
    release();
    await expect(page.getByRole("heading", { name: "還沒有攝影機" })).toBeVisible();

    mode = "html";
    await page.reload();
    await expect(page.getByRole("heading", { name: "無法載入攝影機" })).toBeVisible();
    await expect(page.getByRole("alert")).toContainText("後端服務沒有回應（502）");
    mode = "real";
    await page.getByRole("button", { name: "重試" }).click();
    await expect(page.getByText("大廳").first()).toBeVisible();

    mode = "down";
    await expect(page.getByRole("alert")).toContainText("連不上伺服器", { timeout: 20_000 });
    await expect(page.getByText("大廳").first()).toBeVisible();
    mode = "real";
    await page.getByRole("button", { name: "重試" }).click();
    await expect(page.getByRole("alert")).toHaveCount(0);
  });

  test(`${heading}：直接開啟與重新整理`, async ({ page }) => {
    await page.goto(path);
    await expect(title(page, heading)).toBeVisible();
    await page.reload();
    await expect(title(page, heading)).toBeVisible();
    await expect(page.getByRole("link", { name: heading })).toHaveAttribute("aria-current", "page");
  });

  for (const width of [1440, 1024, 375]) {
    test(`${heading}：寬度 ${width} 不會水平捲動，且沒有嚴重的無障礙問題`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.goto(path);
      await expect(page.getByText("大廳").first()).toBeVisible();

      const check = async () => {
        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
        const { violations } = await new AxeBuilder({ page }).analyze();
        const serious = violations.filter(({ impact }) => impact === "serious" || impact === "critical");
        expect(serious.map(({ id, nodes }) => `${id}: ${nodes[0].html}`)).toEqual([]);
      };
      await check();

      // 詳細資訊與表單開啟時也要成立
      await (path === "/" ? tile(page, "大廳") : page.getByRole("button", { name: "大廳", exact: true })).click();
      await expect(page.getByRole("heading", { level: 2, name: "大廳" })).toBeVisible();
      await page.waitForTimeout(300);
      await check();
      await page.getByRole("button", { name: /^編輯(裝置)?$/ }).click();
      await expect(page.getByRole("dialog", { name: "編輯「大廳」" })).toBeVisible();
      await page.waitForTimeout(300);
      await check();
    });
  }
}

async function tabTo(page: Page, name: string) {
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press("Tab");
    const label = await page.evaluate(() => {
      const element = document.activeElement as HTMLElement | null;
      return element?.getAttribute("aria-label") ?? element?.innerText ?? "";
    });
    if (label.includes(name)) return;
  }
  throw new Error(`無法用 Tab 移到「${name}」`);
}

test("只用鍵盤選取攝影機並編輯裝置", async ({ page }) => {
  await page.goto("/");
  await expect(tile(page, "大廳")).toBeVisible();
  await tabTo(page, "大廳");
  await page.keyboard.press("Enter");
  await expect(tile(page, "大廳")).toHaveAttribute("aria-pressed", "true");

  await tabTo(page, "編輯裝置");
  await page.keyboard.press("Enter");
  const name = page.getByLabel("名稱");
  await expect(page.getByRole("dialog")).toBeVisible();
  for (let i = 0; i < 5 && !(await name.evaluate((el) => el === document.activeElement)); i++) {
    await page.keyboard.press("Tab");
  }
  await page.keyboard.press("End");
  await page.keyboard.type("二號");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(tile(page, "大廳二號")).toBeVisible();
  // 關閉後焦點回到原本的按鈕
  await expect(page.getByRole("button", { name: "編輯裝置" })).toBeFocused();
});

test("減少動態效果時，抽屜沒有動畫", async ({ browser }) => {
  const durations = async (reducedMotion: "reduce" | "no-preference") => {
    const page = await browser.newPage({ reducedMotion });
    await page.goto("/devices");
    await page.getByRole("button", { name: "新增攝影機" }).click();
    const result = await page.evaluate(() =>
      document.getAnimations().map((animation) => Number(animation.effect?.getComputedTiming().duration ?? 0)),
    );
    await page.close();
    return result.filter((duration) => duration > 0);
  };
  expect(await durations("no-preference")).not.toEqual([]);
  expect(await durations("reduce")).toEqual([]);
});

test("API 文件可開啟，且介面沒有聊天功能", async ({ page, api }) => {
  const docs = await api.get("/docs");
  expect(docs.status()).toBe(200);
  expect(await docs.text()).toContain("/api/devices");
  await page.goto("/");
  await expect(tile(page, "大廳")).toBeVisible();
  await expect(page.getByText(/AI 問答/)).toHaveCount(0);
  await expect(page.locator("textarea")).toHaveCount(0);
});
