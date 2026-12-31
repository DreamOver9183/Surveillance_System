import { Maximize, RotateCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { streamUrl } from "../../api/client";
import { messageOf } from "../../api/errors";
import { useCameras, useReconnect } from "../../api/queries";
import type { Camera } from "../../api/types";
import { toggleFullscreen, usePageVisible } from "../../lib/hooks";
import { connectionOf, formatTime } from "../../lib/status";

const MAX_RETRY_DELAY = 10_000;
const CHECK_INTERVAL = 2_000;

/** MJPEG 影像。version 改變（換來源或後端重啟）時由上層的 key 重新掛載。 */
function MjpegImage({ camera, version }: { camera: Camera; version: string }) {
  const ref = useRef<HTMLImageElement>(null);
  const [attempt, setAttempt] = useState(0);
  const failures = useRef(0);
  const timer = useRef<number>();

  useEffect(() => {
    const image = ref.current!;
    image.src = streamUrl(camera.id, `${version}.${attempt}`);
    return () => {
      clearTimeout(timer.current);
      // 只移除元素時，瀏覽器不會立刻關閉 MJPEG 連線
      image.removeAttribute("src");
    };
  }, [camera.id, version, attempt]);

  // 收過影格後連線才中斷時，瀏覽器不會觸發 error，只會讓圖片失效
  useEffect(() => {
    let loaded = false;
    const check = setInterval(() => {
      const broken = ref.current!.naturalWidth === 0;
      if (loaded && broken) setAttempt((value) => value + 1);
      loaded = !broken;
    }, CHECK_INTERVAL);
    return () => clearInterval(check);
  }, []);

  const retry = () => {
    const delay = Math.min(1_000 * 2 ** failures.current, MAX_RETRY_DELAY);
    failures.current += 1;
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setAttempt((value) => value + 1), delay);
  };

  return (
    <img
      ref={ref}
      alt={`${camera.name} 的即時畫面`}
      onLoad={() => {
        failures.current = 0;
      }}
      onError={retry}
    />
  );
}

/** 每次從連不上伺服器恢復就加一。中斷期間影像連線可能已失效，而後端的版本沒有改變。 */
function useRecoveries(): number {
  const failing = useCameras().staleSince !== null;
  const [count, setCount] = useState(0);
  const wasFailing = useRef(false);
  useEffect(() => {
    if (wasFailing.current && !failing) setCount((value) => value + 1);
    wasFailing.current = failing;
  }, [failing]);
  return count;
}

export function LiveView({ camera }: { camera: Camera }) {
  const stage = useRef<HTMLDivElement>(null);
  const reconnect = useReconnect(camera.id);
  const pageVisible = usePageVisible();
  const recoveries = useRecoveries();
  const { runtime } = camera;

  if (camera.status === "online" && runtime?.connected) {
    const version = `${runtime.stream_version}.${recoveries}`;
    return (
      <div className="live" ref={stage}>
        {pageVisible && <MjpegImage key={version} camera={camera} version={version} />}
        <button
          type="button"
          className="icon-button live-fullscreen"
          aria-label="全螢幕"
          onClick={() => void toggleFullscreen(stage.current!)}
        >
          <Maximize aria-hidden />
        </button>
      </div>
    );
  }

  const { label, hint, canReconnect } = connectionOf(camera);
  return (
    <div className="live live-off">
      <strong>{label}</strong>
      <p>{hint}</p>
      {runtime?.last_frame_at && <p>最後畫面 {formatTime(runtime.last_frame_at)}</p>}
      {canReconnect && (
        <button
          type="button"
          className="button"
          onClick={() => reconnect.mutate()}
          disabled={reconnect.isPending}
        >
          <RotateCw aria-hidden />
          重新連線
        </button>
      )}
      {reconnect.isError && <p role="alert">{messageOf(reconnect.error)}</p>}
    </div>
  );
}
