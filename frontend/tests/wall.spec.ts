import { compose, expect, expectColor, openStreams, rtsp, test, tile, trackSnapshots } from "./helpers";

test("異常優先排序，搜尋與篩選結果正確", async ({ page }) => {
  await page.goto("/");
  await expect(tile(page, "機房")).toContainText("連不上攝影機", { timeout: 15_000 });
  await expect(tile(page, "大廳")).toContainText("已連線", { timeout: 15_000 });
  await expect(tile(page, "停車場")).toContainText("已連線", { timeout: 15_000 });

  const names = page.locator(".tile-name");
  await expect(names.first()).toHaveText("機房");
  expect((await names.allTextContents()).slice(1, 3).sort()).toEqual(["停車場", "大廳"].sort());
  expect((await names.allTextContents()).slice(3).sort()).toEqual(["倉庫", "天台"].sort());

  await page.getByRole("button", { name: /^未啟用 2$/ }).click();
  await expect(names).toHaveCount(2);
  await page.getByRole("button", { name: /^需要處理 1$/ }).click();
  await expect(names).toHaveText(["機房"]);
  await page.getByRole("button", { name: /^全部/ }).click();

  await page.getByLabel("搜尋攝影機").fill("b1");
  await expect(names).toHaveText(["停車場"]);
  await page.getByLabel("搜尋攝影機").fill("10.20.0.5");
  await expect(names).toHaveText(["天台"]);
  await page.getByLabel("搜尋攝影機").fill("不存在");
  await page.getByRole("button", { name: "清除搜尋與篩選" }).click();
  await expect(names).toHaveCount(5);
});

test("格狀畫面只用縮圖，選取後只開一條 MJPEG", async ({ page, api }) => {
  const snapshots = trackSnapshots(page);
  await page.goto("/");
  await expect(tile(page, "大廳").locator("img")).toBeVisible({ timeout: 15_000 });
  await expect(tile(page, "停車場").locator("img")).toBeVisible({ timeout: 15_000 });
  expect(openStreams()).toBe(0);

  await tile(page, "大廳").click();
  await expectColor(page, ".live img", [0xcc, 0x33, 0x33], 10_000);
  expect(openStreams()).toBe(1);
  await tile(page, "停車場").click();
  await expectColor(page, ".live img", [0x33, 0xaa, 0x55], 10_000);
  await expect.poll(openStreams).toBe(1);

  await tile(page, "倉庫").click();
  await expect(page.locator(".live-off")).toContainText("維護中");
  await expect(page.locator(".live img")).toHaveCount(0);
  await expect.poll(openStreams).toBe(0);

  expect(new Set(snapshots.map((url) => url.search))).toEqual(new Set(["?width=480"]));
  for (const name of ["倉庫", "天台"]) {
    const { id } = await api.device(name);
    expect(snapshots.filter((url) => url.pathname === `/api/devices/${id}/snapshot`)).toHaveLength(0);
    expect((await api.get(`/api/devices/${id}/snapshot`)).status()).toBe(409);
  }
});

test("分頁隱藏後停止所有請求，回來後恢復", async ({ page }) => {
  await page.goto("/");
  await tile(page, "大廳").click();
  await expect(page.locator(".live img")).toBeVisible({ timeout: 15_000 });

  const setVisibility = (state: string) =>
    page.evaluate((value) => {
      Object.defineProperty(document, "visibilityState", { value, configurable: true });
      document.dispatchEvent(new Event("visibilitychange", { bubbles: true }));
    }, state);
  await setVisibility("hidden");
  await page.waitForTimeout(3_000);
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  await page.waitForTimeout(3_000);
  expect(requests).toEqual([]);
  expect(openStreams()).toBe(0);

  await setVisibility("visible");
  await expect.poll(() => requests.some((url) => url.includes("/snapshot"))).toBe(true);
  await expect.poll(openStreams).toBe(1);
});

test.describe("攝影機斷線", () => {
  test.afterEach(() => compose("up", "-d", "--wait", "--no-build", "rtsp-cam2"));

  test("保留最後畫面，恢復後可立即重新連線", async ({ page, api }) => {
    test.setTimeout(120_000);
    await page.goto("/");
    await expect(tile(page, "停車場").locator("img")).toBeVisible({ timeout: 15_000 });
    await tile(page, "停車場").click();

    compose("stop", "rtsp-cam2");
    await expect(tile(page, "停車場")).toContainText(/連線中斷|連不上攝影機|畫面停止更新/, { timeout: 20_000 });
    // 必須是攝影機真正的最後一格，不是後端產生的佔位圖
    await expectColor(page, ".tile-aged img", [0x33, 0xaa, 0x55], 1_000);
    await expect(tile(page, "停車場")).toContainText(/最後畫面 \d\d:\d\d:\d\d/);
    const reconnect = page.waitForResponse((response) => response.url().endsWith("/reconnect"));
    await page.getByRole("button", { name: "重新連線" }).click();
    expect((await reconnect).status()).toBe(202);
    await page.screenshot({ path: test.info().outputPath("disconnected.png") });
    // 等退避時間拉長，才能證明是按鈕讓它提早重試
    await page.waitForTimeout(15_000);

    compose("up", "-d", "--wait", "--no-build", "rtsp-cam2");
    const { id } = await api.device("停車場");
    if (!(await api.runtime(id)).connected) await page.getByRole("button", { name: "重新連線" }).click();
    await expect(tile(page, "停車場")).toContainText("已連線", { timeout: 10_000 });
    await expectColor(page, ".live img", [0x33, 0xaa, 0x55], 10_000);
  });
});

test("換來源後，觀看中的畫面自動更新", async ({ page, api }) => {
  await page.goto("/");
  await tile(page, "大廳").click();
  await expectColor(page, ".live img", [0xcc, 0x33, 0x33], 15_000);

  const device = await api.device("大廳");
  await api.update(device.id, { ...device, rtsp_url: rtsp("cam3") });
  await expectColor(page, ".live img", [0x33, 0x55, 0xcc], 5_000);
});

test("開關人臉偵測", async ({ page, api }) => {
  const { id } = await api.device("大廳");
  await page.goto(`/?camera=${id}`);
  const toggle = page.getByRole("switch", { name: "人臉偵測" });
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await expect(page.locator(".detection-count")).toHaveText(/[1-9]/, { timeout: 30_000 });
  await expect(tile(page, "大廳")).toContainText(/人臉 [1-9]/);
  expect((await api.device("大廳")) as object).toMatchObject({ face_detection_enabled: true });

  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await expect(page.locator(".detection-count")).toHaveText("—");
  expect((await api.device("大廳")) as object).toMatchObject({ face_detection_enabled: false });
});

test("偵測失敗時顯示原因，人臉數不顯示 0", async ({ page, api }) => {
  const { id } = await api.device("大廳");
  const message = "模型檔驗證失敗，請更換檔案後重新開啟偵測";
  await page.route("**/api/ai/camera-summary", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.devices.find((device: { id: number }) => device.id === id), {
      face_detection_enabled: true, face_count: null, detector_status: "error", detector_error: message,
    });
    await route.fulfill({ response, json: body });
  });
  await page.goto(`/?camera=${id}`);
  await expect(page.locator(".detection")).toContainText("偵測失敗");
  await expect(page.locator(".detection")).toContainText(message);
  await expect(page.locator(".detection-count")).toHaveText("—");
});

test("沒有影像來源時提示設定方式，且不請求影像", async ({ page, api }) => {
  const { id } = await api.device("大廳");
  await page.route("**/api/ai/camera-summary", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    Object.assign(body.devices.find((device: { id: number }) => device.id === id), {
      connected: false, reason: "no_source", last_frame_at: null,
    });
    await route.fulfill({ response, json: body });
  });
  const snapshots = trackSnapshots(page);
  await page.goto(`/?camera=${id}`);
  await expect(tile(page, "大廳")).toContainText("尚未設定影像來源");
  await expect(page.locator(".live-off")).toContainText("填寫它的 RTSP 網址");
  await expect(page.getByRole("button", { name: "重新連線" })).toHaveCount(0);
  await expect(page.getByRole("switch", { name: "人臉偵測" })).toBeDisabled();
  await page.waitForTimeout(2_500);
  expect(snapshots.filter((url) => url.pathname.includes(`/devices/${id}/`))).toHaveLength(0);
  expect(openStreams()).toBe(0);
});

test("連到已刪除的攝影機時說明原因", async ({ page }) => {
  await page.goto("/?camera=999999");
  await expect(page.getByRole("heading", { name: "找不到這台攝影機" })).toBeVisible();
});

test("後端卡住不回應時，會提示資料過期，恢復後可重試", async ({ page }) => {
  await page.goto("/");
  await expect(tile(page, "大廳")).toContainText("已連線", { timeout: 15_000 });
  let hung = true;
  await page.route("**/api/ai/camera-summary", async (route) => {
    if (!hung) await route.continue();
  });
  await expect(page.getByRole("alert")).toContainText("沒有在 10 秒內回應", { timeout: 16_000 });
  hung = false;
  // 若自動更新又送出一個卡住的請求，要等它逾時後才能按
  await page.getByRole("button", { name: "重試" }).click({ timeout: 12_000 }).catch(() => {});
  await expect(page.getByRole("alert")).toHaveCount(0, { timeout: 14_000 });
});

test("視窗較窄時，全螢幕不會被版面切換中斷", async ({ page }) => {
  // 測試用瀏覽器進入全螢幕時不會改變視窗大小，因此模擬真實順序：先變大，才進入全螢幕
  await page.exposeFunction("enlarge", () => page.setViewportSize({ width: 1920, height: 1080 }));
  await page.addInitScript(() => {
    const original = Element.prototype.requestFullscreen;
    Element.prototype.requestFullscreen = async function () {
      await (window as unknown as { enlarge: () => Promise<void> }).enlarge();
      while (innerWidth < 1920) await new Promise(requestAnimationFrame);
      await new Promise((resolve) => setTimeout(resolve, 200));
      return original.call(this);
    };
  });
  await page.setViewportSize({ width: 960, height: 800 });
  await page.goto("/");
  await tile(page, "大廳").click();
  await expectColor(page, ".live img", [0xcc, 0x33, 0x33], 15_000);
  const inFullscreen = () => page.evaluate(() => document.fullscreenElement?.className ?? null);
  await page.getByRole("button", { name: "全螢幕" }).click();
  await expect.poll(inFullscreen).toBe("live");
  await page.waitForTimeout(500);
  expect(await inFullscreen()).toBe("live");

  await page.evaluate(() => document.exitFullscreen());
  // 結束後才依新的寬度切換成側欄
  await expect(page.getByRole("complementary", { name: "詳細資訊" })).toBeVisible();
});

test.describe("前端服務重新啟動", () => {
  test.afterEach(() => compose("up", "-d", "--wait", "--no-build", "frontend"));

  test("觀看中的畫面會自動恢復", async ({ page }) => {
    await page.goto("/");
    await tile(page, "大廳").click();
    await expectColor(page, ".live img", [0xcc, 0x33, 0x33], 15_000);
    compose("restart", "frontend");
    await expectColor(page, ".live img", [0xcc, 0x33, 0x33], 20_000);
    await expect.poll(openStreams, { timeout: 10_000 }).toBe(1);
  });
});
