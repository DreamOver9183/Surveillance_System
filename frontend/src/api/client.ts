import { errorFromResponse, networkError } from "./errors";
import type { Device, DeviceInput, Summary } from "./types";

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw networkError();
  }
  if (!response.ok) throw await errorFromResponse(response);
  return response;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init);
  try {
    return await response.json();
  } catch {
    // 狀態碼正常但內容不是 JSON，通常是代理設定錯誤
    throw await errorFromResponse(new Response(null, { status: 502 }));
  }
}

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
    send(`/api/devices/${id}/snapshot?width=${width}`, { signal }).then((response) =>
      // 斷線時後端回傳說明圖，不是攝影機的畫面
      response.headers.get("X-Frame-Live") === "false" ? null : response.blob(),
    ),
};

export const streamUrl = (id: number, version: string) =>
  `/api/devices/${id}/stream?v=${encodeURIComponent(version)}`;
