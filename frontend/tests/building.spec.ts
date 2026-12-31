import { readFileSync } from "node:fs";
import type { Page } from "@playwright/test";
import { pickCamera } from "../src/features/building/pick";
import type { Metadata } from "../src/features/building/types";
import { type Api, expect, expectAccessibleLayout, test } from "./helpers";

const metadata: Metadata = JSON.parse(
  readFileSync(new URL("../public/building/metadata.json", import.meta.url), "utf-8"),
);
const cameraId = (name: string) => metadata.cameras.find((camera) => camera.name === name)!.globalId;

/** 狀態色 --ok：連線正常的攝影機標記 */
const LINKED_COLOR = [0x7f, 0xd3, 0xa0];

async function linkLobby(api: Api) {
  const device = await api.device("大廳");
  const { rtsp_url: _masked, ...input } = device;
  await api.update(device.id, { ...input, ip_address: "192.168.10.102", bim_global_id: cameraId("CAM-F02") });
  await expect.poll(async () => (await api.runtime(device.id)).connected, { timeout: 15_000 }).toBe(true);
  return device.id;
}

const floorCamera = (page: Page, name: string) => page.locator(".floor-camera", { hasText: name });
const details = (page: Page) => page.getByLabel("詳細資訊");

async function openBuilding(page: Page) {
  await page.goto("/floors");
  await expect(page.locator("canvas")).toBeVisible();
  await expect(page.getByRole("group", { name: "牆面顯示方式" })).toBeVisible();
  await expect.poll(() => drawnRatio(page), { timeout: 15_000 }).toBeGreaterThan(0.05);
}

/** 截下畫布並交給瀏覽器解碼，回傳 RGBA。 */
async function canvasPixels(page: Page) {
  const image = (await page.locator("canvas").screenshot()).toString("base64");
  return page.evaluateHandle(async (data) => {
    const bitmap = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    const context = canvas.getContext("2d")!;
    context.drawImage(bitmap, 0, 0);
    return context.getImageData(0, 0, bitmap.width, bitmap.height);
  }, image);
}

/** 不是底色的像素比例，用來判斷模型已畫出。 */
async function drawnRatio(page: Page) {
  return (await canvasPixels(page)).evaluate(({ data }) => {
    let drawn = 0;
    for (let i = 0; i < data.length; i += 4) if (data[i] + data[i + 1] + data[i + 2] > 120) drawn++;
    return drawn / (data.length / 4);
  });
}

test("半透明真的會改變畫面", async ({ page }) => {
  await openBuilding(page);
  const solid = await canvasPixels(page);
  await page.getByRole("button", { name: "半透明" }).click();
  await page.waitForTimeout(500);
  const translucent = await canvasPixels(page);
  const changed = await page.evaluate(
    ([a, b]) => {
      let count = 0;
      for (let i = 0; i < a.data.length; i += 4) {
        if (Math.abs(a.data[i] - b.data[i]) + Math.abs(a.data[i + 1] - b.data[i + 1]) > 20) count++;
      }
      return count / (a.data.length / 4);
    },
    [solid, translucent] as const,
  );
  expect(changed).toBeGreaterThan(0.01);
});

test("隔離樓層後點選模型中的攝影機，並開啟同一台的監看", async ({ page, api }) => {
  const id = await linkLobby(api);
  await openBuilding(page);
  await expect(floorCamera(page, "大廳")).toContainText("已連線");
  await page.getByRole("button", { name: "只顯示 F2", exact: true }).click();
  await page.waitForTimeout(500);

  // 找出標記在畫面上的位置；其他樓層只是隱藏，點選時必須被略過
  const position = await (await canvasPixels(page)).evaluate(({ data, width }, [r, g, b]) => {
    let count = 0;
    let x = 0;
    let y = 0;
    for (let i = 0; i < data.length; i += 4) {
      if (Math.abs(data[i] - r) < 8 && Math.abs(data[i + 1] - g) < 8 && Math.abs(data[i + 2] - b) < 8) {
        count++;
        x += (i / 4) % width;
        y += Math.floor(i / 4 / width);
      }
    }
    return { count, x: x / count, y: y / count };
  }, LINKED_COLOR);
  expect(position.count).toBeGreaterThan(50);
  await page.locator("canvas").click({ position });

  await expect(page.getByRole("heading", { name: "CAM-F02" })).toBeVisible();
  await expect(details(page).locator(".facts").first()).toContainText("192.168.10.102");
  await page.getByRole("link", { name: "開啟監看" }).click();
  await expect(page).toHaveURL(`/?camera=${id}`);
  await expect(page.getByAltText("大廳 的即時畫面")).toBeVisible({ timeout: 15_000 });
});

test("連結既有裝置；已連結其他位置的裝置不能選", async ({ page, api }) => {
  await linkLobby(api);
  await page.goto("/floors");
  await floorCamera(page, "CAM-F03").click();
  await expect(details(page)).toContainText("192.168.10.103");
  const select = page.getByLabel("連結既有裝置");
  await expect(select.locator("option", { hasText: "大廳" })).toHaveText("大廳（已連結 CAM-F02）");
  await expect(select.locator("option", { hasText: "大廳" })).toBeDisabled();

  await select.selectOption({ label: "停車場" });
  await page.getByRole("button", { name: "連結", exact: true }).click();
  await expect(floorCamera(page, "停車場")).toBeVisible();
  await expect(page.getByRole("link", { name: "開啟監看" })).toBeVisible();
  const device = await api.device("停車場");
  expect(device.bim_global_id).toBe(cameraId("CAM-F03"));
  expect(device.rtsp_url).toBe("rtsp://viewer:***@rtsp-test:8554/cam2");
});

test("連結成功的通知不受回應順序影響", async ({ page }) => {
  let delay = 0;
  await page.route("**/api/ai/camera-summary", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, delay));
    await route.continue();
  });
  await page.goto("/floors");
  await floorCamera(page, "CAM-F03").click();
  await page.getByLabel("連結既有裝置").selectOption({ label: "停車場" });
  delay = 800; // 裝置清單先更新，連結表單隨即消失
  await page.getByRole("button", { name: "連結", exact: true }).click();
  await expect(page.getByText("已將「停車場」連結到 CAM-F03")).toBeVisible();
});

test("點選時略過看得穿的牆面，但不會選到樓板後面的攝影機", () => {
  const kinds = { wall: "wall", slab: "slab", camera: "camera" } as const;
  expect(pickCamera(["wall", "camera"], kinds, "translucent")).toBe("camera");
  expect(pickCamera(["wall", "camera"], kinds, "wireframe")).toBe("camera");
  expect(pickCamera(["wall", "slab", "camera"], kinds, "translucent")).toBeNull();
  expect(pickCamera(["wall", "camera"], kinds, "solid")).toBeNull();
  expect(pickCamera(["camera", "wall"], kinds, "solid")).toBe("camera");
  expect(pickCamera([], kinds, "translucent")).toBeNull();
});

test("模型與資料每次都向伺服器確認是否更新", async ({ page }) => {
  for (const file of ["metadata.json", "smart_building.glb"]) {
    const response = await page.request.get(`/building/${file}`);
    expect(response.status()).toBe(200);
    expect(response.headers()["cache-control"]).toBe("no-cache");
  }
});

test("用模型資料建立裝置", async ({ page, api }) => {
  await page.goto("/floors");
  await floorCamera(page, "CAM-F04").click();
  await page.getByRole("button", { name: "用模型資料建立裝置" }).click();
  await expect(page.getByLabel("名稱")).toHaveValue("CAM-F04");
  await expect(page.getByLabel("位置")).toHaveValue("F4 Ceiling-SW-Corner");
  await expect(page.getByLabel("IP 位址")).toHaveValue("192.168.10.104");
  await expect(page.getByLabel("RTSP 網址")).toHaveValue("rtsp://192.168.10.104:554/stream1");
  await expect(page.getByLabel("型號")).toHaveValue("Generic-IPCam-4MP");
  await expect(page.getByLabel("3D 對應")).toHaveValue(cameraId("CAM-F04"));

  await page.getByLabel("狀態").selectOption({ label: "維護中" });
  await page.getByLabel("MAC 位址").fill("02:00:00:00:E3:04");
  await page.getByLabel("製造商").fill("Generic");
  await page.getByLabel("序號").fill("E2E-F04");
  await page.getByLabel("製造日期").fill("2024-01-01");
  await page.getByLabel("保固到期日").fill("2030-01-01");
  await page.getByRole("dialog").getByRole("button", { name: "新增攝影機" }).click();
  await expect(floorCamera(page, "CAM-F04")).toContainText("維護中");
  expect((await api.device("CAM-F04")).bim_global_id).toBe(cameraId("CAM-F04"));
});

test("表單：已被使用的 3D 對應不能選，失效的對應可以清除", async ({ page, api }) => {
  await linkLobby(api);
  const parking = await api.device("停車場");
  const { rtsp_url: _masked, ...input } = parking;
  await api.update(parking.id, { ...input, bim_global_id: "no-longer-exists" });

  await page.goto("/devices");
  await page.getByRole("button", { name: "編輯 停車場" }).click();
  const field = page.getByLabel("3D 對應");
  await expect(field.locator("option:checked")).toHaveText("對應已失效");
  await expect(field).toHaveAccessibleDescription(/已不存在/);
  const taken = field.locator("option", { hasText: "CAM-F02" });
  await expect(taken).toBeDisabled();
  await expect(taken).toContainText("大廳");

  await field.selectOption({ label: "不對應" });
  await page.getByRole("button", { name: "儲存變更" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await api.device("停車場")).bim_global_id).toBeNull();
});

test("建築物資料載入失敗時，仍可修改裝置且保留原對應", async ({ page, api }) => {
  await linkLobby(api);
  await page.route("**/building/metadata.json", (route) => route.fulfill({ status: 404, body: "not found" }));
  await page.goto("/devices");
  await page.getByRole("button", { name: "編輯 大廳" }).click();
  await expect(page.getByLabel("3D 對應")).toBeDisabled();
  await expect(page.getByLabel("3D 對應")).toHaveAccessibleDescription(/不會變更 3D 對應/);
  await page.getByLabel("名稱").fill("大廳改名");
  const request = page.waitForRequest((item) => item.method() === "PUT");
  await page.getByRole("button", { name: "儲存變更" }).click();
  expect((await request).postDataJSON()).not.toHaveProperty("bim_global_id");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await api.device("大廳改名")).bim_global_id).toBe(cameraId("CAM-F02"));

  await page.goto("/floors");
  await expect(page.getByRole("heading", { name: "無法載入建築物" })).toBeVisible();
  await page.unroute("**/building/metadata.json");
  await page.getByRole("button", { name: "重試" }).click();
  await expect(floorCamera(page, "大廳改名")).toBeVisible();
});

test("模型檔不存在時可以重試，清單照常運作", async ({ page }) => {
  await page.route("**/*.glb", (route) => route.fulfill({ status: 404, body: "" }));
  await page.goto("/floors");
  await expect(page.getByRole("heading", { name: "無法載入 3D 模型" })).toBeVisible();
  await floorCamera(page, "CAM-F05").click();
  await expect(details(page)).toContainText("192.168.10.105");
  await page.unroute("**/*.glb");
  await page.getByRole("button", { name: "重試" }).click();
  await expect.poll(() => drawnRatio(page), { timeout: 15_000 }).toBeGreaterThan(0.05);
});

test("不支援 WebGL 時，清單仍可操作", async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
      return type.startsWith("webgl") ? null : Reflect.apply(original, this, [type, ...rest]);
    } as typeof original;
  });
  await page.goto("/floors");
  await expect(page.getByRole("heading", { name: "這個瀏覽器無法顯示 3D 模型" })).toBeVisible();
  await floorCamera(page, "CAM-F06").click();
  await expect(details(page)).toContainText("192.168.10.106");
});

test("WebGL 中斷後清單仍可操作，且可以重新載入", async ({ page }) => {
  await openBuilding(page);
  await page.evaluate(() => {
    const canvas = document.querySelector("canvas")!;
    canvas.getContext("webgl2")!.getExtension("WEBGL_lose_context")!.loseContext();
  });
  await expect(page.getByRole("heading", { name: "3D 畫面已中斷" })).toBeVisible();
  await floorCamera(page, "CAM-F07").click();
  await expect(details(page)).toContainText("192.168.10.107");
  await page.getByRole("button", { name: "重試" }).click();
  await expect(page.getByRole("heading", { name: "3D 畫面已中斷" })).toHaveCount(0);
  await expect.poll(() => drawnRatio(page), { timeout: 15_000 }).toBeGreaterThan(0.05);
});

test("監看牆不會下載 3D 程式碼與模型", async ({ page }) => {
  const requests: string[] = [];
  page.on("request", (request) => requests.push(new URL(request.url()).pathname));
  const heavy = () => requests.filter((path) => /BuildingViewer|\.glb$/.test(path));
  await page.goto("/");
  await expect(page.locator(".tile").first()).toBeVisible();
  await page.waitForLoadState("load");
  expect(heavy()).toEqual([]);
  // 確認上面的比對條件有效
  await page.getByRole("link", { name: "3D 樓層" }).click();
  await expect.poll(() => heavy().length).toBeGreaterThanOrEqual(2);
});

test("直接開啟與重新整理 /floors", async ({ page }) => {
  await page.goto("/floors");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "3D 樓層" })).toBeVisible();
});

for (const width of [1440, 1024, 375]) {
  test(`3D 樓層：寬度 ${width} 不會水平捲動，且沒有嚴重的無障礙問題`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/floors");
    await expect(floorCamera(page, "CAM-F03")).toBeVisible();
    await expectAccessibleLayout(page);
    await floorCamera(page, "CAM-F03").click();
    await expect(page.getByRole("heading", { level: 2, name: "CAM-F03" })).toBeVisible();
    await page.waitForTimeout(300);
    await expectAccessibleLayout(page);
  });
}
