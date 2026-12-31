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

export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (notify) => {
      const list = matchMedia(query);
      list.addEventListener("change", notify);
      return () => list.removeEventListener("change", notify);
    },
    () => matchMedia(query).matches,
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
