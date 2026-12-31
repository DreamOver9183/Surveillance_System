import { type RefObject, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api } from "../api/client";

const SNAPSHOT_WIDTH = 480;
const SNAPSHOT_INTERVAL = 1_000;
const SNAPSHOT_RETRY = 3_000;

function subscribeVisibility(notify: () => void) {
  document.addEventListener("visibilitychange", notify);
  return () => document.removeEventListener("visibilitychange", notify);
}

export function usePageVisible(): boolean {
  return useSyncExternalStore(subscribeVisibility, () => document.visibilityState !== "hidden");
}

// 進入全螢幕時，視窗先變大，fullscreenElement 之後才有值，因此從要求全螢幕時就開始記錄
let enteringFullscreen = false;

export async function toggleFullscreen(element: Element) {
  if (document.fullscreenElement) return document.exitFullscreen();
  enteringFullscreen = true;
  try {
    await element.requestFullscreen();
  } finally {
    enteringFullscreen = false;
  }
}

/**
 * 依視窗寬度決定版面。全螢幕期間與 frozen 為 true 時維持原本的結果：
 * 切換版面會重新掛載內容，使全螢幕立即結束，或讓浮層蓋住開啟中的表單。
 */
export function useLayoutQuery(query: string, frozen: boolean): boolean {
  const layout = useRef<boolean>();
  return useSyncExternalStore(
    (notify) => {
      const list = matchMedia(query);
      list.addEventListener("change", notify);
      document.addEventListener("fullscreenchange", notify);
      return () => {
        list.removeEventListener("change", notify);
        document.removeEventListener("fullscreenchange", notify);
      };
    },
    () => {
      const hold = frozen || enteringFullscreen || document.fullscreenElement !== null;
      if (layout.current === undefined || !hold) layout.current = matchMedia(query).matches;
      return layout.current;
    },
  );
}

export function useInView(ref: RefObject<Element>): boolean {
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => setInView(entry.isIntersecting));
    if (ref.current) observer.observe(ref.current);
    return () => observer.disconnect();
  }, [ref]);
  return inView;
}

/**
 * 每秒取一張縮圖，前一張完成才抓下一張。active 為 false 時停止，但保留最後一張。
 * 監看牆不用 MJPEG：HTTP/1.1 每個網域最多 6 條連線，多格 MJPEG 會卡住其他請求。
 */
export function useSnapshot(id: number, version: string | undefined, active: boolean) {
  const [url, setUrl] = useState<string>();
  const current = useRef<string>();

  useEffect(() => {
    // 換了來源，舊畫面不再代表這台攝影機
    return () => {
      if (current.current) URL.revokeObjectURL(current.current);
      current.current = undefined;
      setUrl(undefined);
    };
  }, [id, version]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const { signal } = controller;
    let timer: number;

    const load = async () => {
      const started = performance.now();
      let interval = SNAPSHOT_INTERVAL;
      try {
        const blob = await api.snapshot(id, SNAPSHOT_WIDTH, signal);
        if (signal.aborted) return;
        if (blob) {
          const previous = current.current;
          current.current = URL.createObjectURL(blob);
          setUrl(current.current);
          if (previous) URL.revokeObjectURL(previous);
        }
      } catch {
        if (signal.aborted) return;
        // 原因由狀態查詢顯示，這裡只放慢重試
        interval = SNAPSHOT_RETRY;
      }
      timer = window.setTimeout(load, Math.max(0, interval - (performance.now() - started)));
    };
    void load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [id, version, active]);

  return url;
}
