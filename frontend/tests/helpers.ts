import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { type APIRequestContext, expect, type Page, test as base } from "@playwright/test";
import type { Device, DeviceInput } from "../src/api/types";

const API = process.env.E2E_API_URL ?? "http://localhost:18000";
const SHARED_SOURCE = "rtsp://rtsp-test:8554/cam1";
const ROOT = fileURLToPath(new URL("../..", import.meta.url));

export const rtsp = (path: string) => `rtsp://viewer:pw@rtsp-test:8554/${path}`;

export function deviceInput(index: number, overrides: Partial<DeviceInput> = {}): DeviceInput {
  return {
    name: `測試 ${index}`,
    status: "online",
    location: "1F",
    ip_address: `10.20.0.${index}`,
    mac_address: `02:00:00:00:E2:${index.toString(16).padStart(2, "0").toUpperCase()}`,
    serial_number: `E2E-${index}`,
    model: "C200",
    manufacturer: "SecureEye",
    manufacture_date: "2024-01-15",
    warranty_expiry: "2030-01-15",
    rtsp_url: null,
    ...overrides,
  };
}

/** 每個測試開始時的裝置；大廳使用共用來源（cam1，畫面中有人臉）。 */
const FIXTURE = [
  deviceInput(1, { name: "大廳", location: "1F 北側" }),
  deviceInput(2, { name: "停車場", location: "B1 入口", rtsp_url: rtsp("cam2") }),
  deviceInput(3, { name: "機房", location: "RF", rtsp_url: rtsp("does-not-exist") }),
  deviceInput(4, { name: "倉庫", location: "B2", status: "maintenance" }),
  deviceInput(5, { name: "天台", location: "RF 東側", status: "offline" }),
];

export class Api {
  constructor(private request: APIRequestContext) {}

  async devices(): Promise<Device[]> {
    const response = await this.request.get(`${API}/api/devices`);
    expect(response.status()).toBe(200);
    return response.json();
  }

  async device(name: string): Promise<Device> {
    const found = (await this.devices()).find((device) => device.name === name);
    if (!found) throw new Error(`找不到裝置 ${name}`);
    return found;
  }

  async create(input: DeviceInput): Promise<Device> {
    const response = await this.request.post(`${API}/api/devices`, { data: input });
    expect(response.status(), await response.text()).toBe(201);
    return response.json();
  }

  async update(id: number, input: DeviceInput) {
    const response = await this.request.put(`${API}/api/devices/${id}`, { data: input });
    expect(response.status(), await response.text()).toBe(200);
  }

  async remove(id: number) {
    await this.request.delete(`${API}/api/devices/${id}`);
  }

  async runtime(id: number) {
    const summary = await (await this.request.get(`${API}/api/ai/camera-summary`)).json();
    return summary.devices.find((device: { id: number }) => device.id === id);
  }

  get(path: string) {
    return this.request.get(`${API}${path}`);
  }

  /** 把資料庫還原成 FIXTURE。會刪除其他裝置，因此先確認是隔離的測試環境。 */
  async reset() {
    const summary = await (await this.request.get(`${API}/api/ai/camera-summary`)).json();
    if (summary.rtsp_url !== SHARED_SOURCE) {
      throw new Error(`${API} 不是 surv-e2e 測試環境，為避免刪除正式資料而停止`);
    }
    const existing = await this.devices();
    const known = new Map(FIXTURE.map((input) => [input.serial_number, input]));
    for (const device of existing) {
      if (!known.has(device.serial_number)) await this.remove(device.id);
    }
    for (const input of FIXTURE) {
      const device = existing.find((item) => item.serial_number === input.serial_number);
      if (!device) {
        await this.create(input);
        continue;
      }
      await this.update(device.id, input);
      if (device.bim_global_id) await this.update(device.id, { ...input, bim_global_id: null });
      const url = `${API}/api/devices/${device.id}/face-detection`;
      await this.request.put(url, { data: { enabled: false } });
    }
  }
}

export const test = base.extend<{ api: Api }>({
  api: [
    async ({ request }, use) => {
      const api = new Api(request);
      await api.reset();
      await use(api);
    },
    { auto: true },
  ],
});
export { expect };

export const tile = (page: Page, name: string) => page.locator("button.tile", { hasText: name });

/** 記錄縮圖請求。 */
export function trackSnapshots(page: Page) {
  const snapshots: URL[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname.endsWith("/snapshot")) snapshots.push(url);
  });
  return snapshots;
}

/**
 * 目前開著的 MJPEG 數。瀏覽器收到第一格就回報請求完成，因此改數 nginx 到 backend 的連線；
 * 一般請求很快就結束，取多次取樣的最小值即可排除。
 */
export function openStreams(): number {
  const sample = "for i in 1 2 3 4 5 6; do netstat -tn | grep -c ':8000 .*ESTABLISHED'; sleep 0.1; done; true";
  const counts = compose("exec", "-T", "frontend", "sh", "-c", sample).trim().split(/\s+/).map(Number);
  return Math.min(...counts);
}

/** 圖片中央的顏色是否接近 colors.txt 中的底色。 */
export async function expectColor(page: Page, selector: string, [r, g, b]: [number, number, number], timeout: number) {
  await expect
    .poll(
      () =>
        page.evaluate(
          ([target, ...expected]) => {
            const image = document.querySelector<HTMLImageElement>(target as string);
            if (!image?.naturalWidth) return "沒有影像";
            const canvas = document.createElement("canvas");
            canvas.width = image.naturalWidth;
            canvas.height = image.naturalHeight;
            const context = canvas.getContext("2d")!;
            context.drawImage(image, 0, 0);
            const pixel = [...context.getImageData(canvas.width / 2, canvas.height / 2, 1, 1).data].slice(0, 3);
            return pixel.every((value, i) => Math.abs(value - (expected[i] as number)) <= 25) ? "符合" : `${pixel}`;
          },
          [selector, r, g, b] as const,
        ),
      { timeout },
    )
    .toBe("符合");
}

/** 沒有水平捲動，且沒有 serious 以上的無障礙問題。 */
export async function expectAccessibleLayout(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
  const { violations } = await new AxeBuilder({ page }).analyze();
  const serious = violations.filter(({ impact }) => impact === "serious" || impact === "critical");
  expect(serious.map(({ id, nodes }) => `${id}: ${nodes[0].html}`)).toEqual([]);
}

export function compose(...args: string[]): string {
  const files = ["-f", "docker-compose.yml", "-f", "docker-compose.e2e.yml"];
  return execFileSync("docker", ["compose", "-p", "surv-e2e", ...files, ...args], {
    cwd: ROOT,
    stdio: "pipe",
    encoding: "utf-8",
  });
}
