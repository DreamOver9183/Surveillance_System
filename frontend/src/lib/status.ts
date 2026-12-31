import type { Camera, DeviceStatus } from "../api/types";

export const MANAGEMENT_LABELS: Record<DeviceStatus, string> = {
  online: "啟用",
  offline: "停用",
  maintenance: "維護中",
};

export type Tone = "ok" | "busy" | "bad" | "idle";
export type Group = "attention" | "normal" | "inactive";

export interface Connection {
  tone: Tone;
  label: string;
  /** 下一步可以做什麼；正常時為空 */
  hint: string;
  group: Group;
  canReconnect: boolean;
}

const PROBLEMS = {
  no_source: ["bad", "尚未設定影像來源", "編輯這台裝置，填寫它的 RTSP 網址。"],
  connecting: ["busy", "連線中", "第一次連線通常需要幾秒。"],
  unreachable: ["bad", "連不上攝影機", "確認攝影機已通電、網路相通，且 RTSP 網址正確。"],
  disconnected: ["bad", "連線中斷", "系統會自動重試，也可以立即重新連線。"],
  stalled: ["bad", "畫面停止更新", "攝影機仍有回應但沒有新畫面，可以重新連線。"],
  error: ["bad", "影像讀取失敗", "可以重新連線；若持續發生，請查看後端日誌。"],
} as const;

/** 連線狀態，與「管理狀態」（使用者設定的啟用、停用、維護）是兩件事。 */
export function connectionOf({ status, runtime }: Camera): Connection {
  const inactive = { tone: "idle", group: "inactive", canReconnect: false } as const;
  if (status === "maintenance") {
    return { ...inactive, label: "維護中", hint: "維護期間不連線。完成後把狀態改為「啟用」。" };
  }
  if (status !== "online") {
    return { ...inactive, label: "已停用", hint: "要監看時，把狀態改為「啟用」。" };
  }
  if (runtime?.connected) {
    const broken = runtime.detector_status === "error";
    return {
      tone: "ok",
      label: "已連線",
      hint: "",
      group: broken ? "attention" : "normal",
      canReconnect: false,
    };
  }
  const reason = runtime?.reason ?? "connecting";
  const [tone, label, hint] = PROBLEMS[reason === "not_online" ? "connecting" : reason];
  return { tone, label, hint, group: "attention", canReconnect: reason !== "no_source" };
}

const ORDER: Record<Group, number> = { attention: 0, normal: 1, inactive: 2 };

/** 異常優先，同組依名稱。 */
export function sortCameras(cameras: Camera[]): Camera[] {
  return [...cameras].sort(
    (a, b) =>
      ORDER[connectionOf(a).group] - ORDER[connectionOf(b).group] ||
      a.name.localeCompare(b.name, "zh-Hant", { numeric: true }) ||
      a.id - b.id,
  );
}

export function matches(camera: Camera, search: string): boolean {
  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const text = `${camera.name} ${camera.location} ${camera.ip_address}`.toLowerCase();
  return words.every((word) => text.includes(word));
}

const clock = new Intl.DateTimeFormat("zh-TW", { timeStyle: "medium", hourCycle: "h23" });
const dayAndClock = new Intl.DateTimeFormat("zh-TW", {
  dateStyle: "short",
  timeStyle: "medium",
  hourCycle: "h23",
});

export function formatTime(value: string | number): string {
  const date = new Date(value);
  const isToday = date.toDateString() === new Date().toDateString();
  return (isToday ? clock : dayAndClock).format(date);
}
