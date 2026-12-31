import type { Page } from "@playwright/test";
import { deviceInput, expect, rtsp, test } from "./helpers";

async function fillForm(page: Page, index: number, name: string) {
  const input = deviceInput(index, { name });
  await page.getByLabel("名稱").fill(input.name);
  await page.getByLabel("位置").fill(input.location);
  await page.getByLabel("IP 位址").fill(input.ip_address);
  await page.getByLabel("MAC 位址").fill(input.mac_address);
  await page.getByLabel("序號").fill(input.serial_number);
  await page.getByLabel("型號").fill(input.model);
  await page.getByLabel("製造商").fill(input.manufacturer);
  await page.getByLabel("製造日期").fill(input.manufacture_date);
  await page.getByLabel("保固到期日").fill(input.warranty_expiry);
}

const save = (page: Page) => page.getByRole("button", { name: "儲存變更" }).click();
const row = (page: Page, name: string) => page.getByRole("row", { name });

test("新增、編輯、刪除攝影機", async ({ page, api }) => {
  await page.goto("/devices");
  await page.getByRole("button", { name: "新增攝影機" }).click();
  const dialog = page.getByRole("dialog");
  await fillForm(page, 50, "新的攝影機");
  await dialog.getByRole("button", { name: "新增攝影機" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByText("已新增「新的攝影機」")).toBeVisible();
  await expect(row(page, "新的攝影機")).toContainText("10.20.0.50");

  await page.getByRole("button", { name: "編輯 新的攝影機" }).click();
  await page.getByLabel("位置").fill("3F 走廊");
  await page.getByLabel("狀態").selectOption({ label: "停用" });
  await save(page);
  await expect(row(page, "新的攝影機")).toContainText("3F 走廊");
  await expect(row(page, "新的攝影機")).toContainText("已停用");

  await page.getByRole("button", { name: "新的攝影機", exact: true }).click();
  await page.getByRole("button", { name: "刪除", exact: true }).click();
  await expect(dialog).toContainText("無法復原");
  await dialog.getByRole("button", { name: "取消" }).click();
  await expect(row(page, "新的攝影機")).toBeVisible();
  await page.getByRole("button", { name: "刪除", exact: true }).click();
  await dialog.getByRole("button", { name: "刪除攝影機" }).click();
  await expect(row(page, "新的攝影機")).toHaveCount(0);
  expect((await api.devices()).some((device) => device.name === "新的攝影機")).toBe(false);
});

test("欄位錯誤顯示在各欄位，跨欄位與重複值顯示在表單頂端", async ({ page }) => {
  await page.goto("/devices");
  await page.getByRole("button", { name: "新增攝影機" }).click();
  const dialog = page.getByRole("dialog");
  const submit = dialog.getByRole("button", { name: "新增攝影機" });

  await submit.click();
  await expect(page.getByLabel("名稱")).toHaveAccessibleDescription("請填寫名稱");
  await expect(page.getByLabel("名稱")).toBeFocused();

  await fillForm(page, 51, "錯誤測試");
  await page.getByLabel("IP 位址").fill("999.1.1.1");
  await page.getByLabel("MAC 位址").fill("zz");
  await page.getByLabel("RTSP 網址").fill("http://example.com/live");
  await submit.click();
  await expect(page.getByLabel("IP 位址")).toHaveAccessibleDescription(/不是有效的 IP 位址/);
  await expect(page.getByLabel("MAC 位址")).toHaveAccessibleDescription(/不是有效的 MAC 位址/);
  await expect(page.getByLabel("RTSP 網址")).toHaveAccessibleDescription(/只接受 rtsp/);

  await fillForm(page, 51, "錯誤測試");
  await page.getByLabel("RTSP 網址").fill("");
  await page.getByLabel("保固到期日").fill("2020-01-01");
  await submit.click();
  await expect(dialog.getByRole("alert")).toHaveText("保固到期日不得早於製造日期");

  await page.getByLabel("保固到期日").fill("2030-01-01");
  await page.getByLabel("IP 位址").fill("10.20.0.1");
  await submit.click();
  await expect(dialog.getByRole("alert")).toHaveText("IP 位址已被其他裝置使用");
  await expect(dialog).not.toContainText("[object Object]");
});

test("RTSP 密碼不外洩，且只改名稱不會動到網址", async ({ page, api }) => {
  await page.goto("/devices");
  await page.getByRole("button", { name: "編輯 停車場" }).click();
  await expect(page.getByText("rtsp://viewer:***@rtsp-test:8554/cam2")).toBeVisible();
  await page.getByLabel("名稱").fill("停車場入口");
  const request = page.waitForRequest((item) => item.method() === "PUT");
  await save(page);
  expect((await request).postDataJSON()).not.toHaveProperty("rtsp_url");
  await expect(row(page, "停車場入口")).toBeVisible();
  const renamed = await api.device("停車場入口");
  expect(renamed.rtsp_url).toBe("rtsp://viewer:***@rtsp-test:8554/cam2");
  await expect.poll(async () => (await api.runtime(renamed.id)).connected, { timeout: 15_000 }).toBe(true);

  await page.getByRole("button", { name: "編輯 停車場入口" }).click();
  await page.getByRole("button", { name: "更換", exact: true }).click();
  await page.getByLabel("RTSP 網址").fill(rtsp("cam4"));
  await save(page);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await api.device("停車場入口")).rtsp_url).toBe("rtsp://viewer:***@rtsp-test:8554/cam4");

  await page.getByRole("button", { name: "編輯 停車場入口" }).click();
  await page.getByRole("button", { name: "清除", exact: true }).click();
  await expect(page.getByText("改用共用來源")).toBeVisible();
  await save(page);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await api.device("停車場入口")).rtsp_url).toBeNull();
});

test("有未儲存的變更時，關閉前先確認", async ({ page }) => {
  await page.goto("/devices");
  await page.getByRole("button", { name: "編輯 大廳" }).click();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);

  await page.getByRole("button", { name: "編輯 大廳" }).click();
  await page.getByLabel("名稱").fill("改到一半");
  await page.keyboard.press("Escape");
  await expect(page.getByText("放棄未儲存的變更？")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByText("放棄未儲存的變更？")).toHaveCount(0);
  await expect(page.getByLabel("名稱")).toHaveValue("改到一半");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "放棄變更" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("更換 RTSP 時留空，會依提示改用共用來源", async ({ page, api }) => {
  await page.goto("/devices");
  await page.getByRole("button", { name: "編輯 停車場" }).click();
  await page.getByRole("button", { name: "更換", exact: true }).click();
  await expect(page.getByLabel("RTSP 網址")).toHaveAccessibleDescription(/留空則使用：共用來源/);
  await save(page);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await api.device("停車場")).rtsp_url).toBeNull();
});

test("儲存或刪除進行中不能關閉，失敗時看得到原因", async ({ page }) => {
  await page.route(/\/api\/devices\/\d+$/, async (route) => {
    if (route.request().method() === "GET") return route.continue();
    await new Promise((resolve) => setTimeout(resolve, 1_000));
    await route.fulfill({ status: 400, json: { detail: "模擬的失敗原因" } });
  });
  const dialog = page.getByRole("dialog");
  await page.goto("/devices");

  await page.getByRole("button", { name: "編輯 大廳" }).click();
  await page.getByLabel("名稱").fill("改名");
  await save(page);
  await expect(page.getByRole("button", { name: "儲存中" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await expect(dialog.getByRole("button", { name: "關閉" })).toBeDisabled();
  await expect(dialog).toContainText("模擬的失敗原因");
  await expect(page.getByLabel("名稱")).toHaveValue("改名");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "放棄變更" }).click();

  await page.getByRole("button", { name: "大廳", exact: true }).click();
  await page.getByRole("button", { name: "刪除", exact: true }).click();
  await dialog.getByRole("button", { name: "刪除攝影機" }).click();
  await expect(dialog.getByRole("button", { name: "處理中" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await expect(dialog).toContainText("模擬的失敗原因");
});

test("表單開啟時縮小視窗，表單仍在最上層；儲存通知不會被抽屜蓋住", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 800 });
  await page.goto("/devices");
  await page.getByRole("button", { name: "大廳", exact: true }).click();
  await page.getByRole("button", { name: "編輯", exact: true }).click();
  await page.getByLabel("名稱").fill("大廳二號");
  await page.setViewportSize({ width: 390, height: 800 });
  await page.waitForTimeout(300);
  await expect(page.getByRole("dialog")).toHaveCount(1);
  await page.getByLabel("位置").fill("2F", { timeout: 2_000 });
  await save(page);

  // 表單關閉後，詳細資訊改為占滿寬度的抽屜
  await expect(page.getByRole("dialog", { name: "大廳二號" })).toBeVisible();
  const toast = page.locator(".toast");
  await expect(toast).toContainText("已儲存「大廳二號」");
  const box = (await toast.boundingBox())!;
  const clip = { x: box.x + 6, y: box.y + box.height / 2, width: 1, height: 1 };
  const image = (await page.screenshot({ clip })).toString("base64");
  const pixel = await page.evaluate(async (data) => {
    const bitmap = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const context = new OffscreenCanvas(1, 1).getContext("2d")!;
    context.drawImage(bitmap, 0, 0);
    return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
  }, image);
  expect(pixel).toEqual([0xe9, 0xec, 0xeb]);
});

test("詳細資訊可開啟監看", async ({ page, api }) => {
  const { id } = await api.device("大廳");
  await page.goto("/devices");
  await page.getByRole("button", { name: "大廳", exact: true }).click();
  await expect(page.getByLabel("詳細資訊")).toContainText("E2E-1");
  await page.getByRole("link", { name: "開啟監看" }).click();
  await expect(page).toHaveURL(`/?camera=${id}`);
  await expect(page.getByAltText("大廳 的即時畫面")).toBeVisible({ timeout: 15_000 });
});
