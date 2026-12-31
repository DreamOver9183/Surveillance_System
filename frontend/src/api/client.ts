import { errorFromResponse, networkError, timeoutError } from "./errors";
import type { Device, DeviceInput, Summary } from "./types";

const TIMEOUT = 10_000;

/** 影像串流以外的所有請求。沒有期限的話，後端卡住時畫面會一直顯示舊狀態。 */
async function request<T>(path: string, init: RequestInit, read: (response: Response) => T | Promise<T>): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT);
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  let response: Response;
  try {
    response = await fetch(path, { ...init, signal });
    if (response.ok) return await read(response);
  } catch (error) {
    if (init.signal?.aborted) throw error;
    if (timeout.aborted) throw timeoutError(init.method !== undefined);
    // 狀態碼正常但內容不是 JSON，通常是代理設定錯誤
    if (error instanceof SyntaxError) throw await errorFromResponse(new Response(null, { status: 502 }));
    throw networkError();
  }
  throw await errorFromResponse(response);
}

const json = <T>(path: string, init: RequestInit = {}) => request<T>(path, init, (response) => response.json());
const send = (path: string, init: RequestInit) => request(path, init, () => undefined);

function write(method: "POST" | "PUT", body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

export const api = {
  devices: (signal?: AbortSignal) => json<Device[]>("/api/devices", { signal }),
  summary: (signal?: AbortSignal) => json<Summary>("/api/ai/camera-summary", { signal }),
  create: (input: DeviceInput) => json<Device>("/api/devices", write("POST", input)),
  update: (id: number, input: DeviceInput) => json<Device>(`/api/devices/${id}`, write("PUT", input)),
  remove: (id: number) => send(`/api/devices/${id}`, { method: "DELETE" }),
  setDetection: (id: number, enabled: boolean) =>
    send(`/api/devices/${id}/face-detection`, write("PUT", { enabled })),
  reconnect: (id: number) => send(`/api/devices/${id}/reconnect`, { method: "POST" }),
  snapshot: (id: number, width: number, signal: AbortSignal) =>
    request(`/api/devices/${id}/snapshot?width=${width}`, { signal }, (response) =>
      // 斷線時後端回傳說明圖，不是攝影機的畫面
      response.headers.get("X-Frame-Live") === "false" ? null : response.blob(),
    ),
};

export const streamUrl = (id: number, version: string) =>
  `/api/devices/${id}/stream?v=${encodeURIComponent(version)}`;
