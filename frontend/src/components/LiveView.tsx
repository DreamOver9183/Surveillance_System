import { Maximize, RotateCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { streamUrl } from "../api/client";
import { messageOf } from "../api/errors";
import { useReconnect } from "../api/queries";
import type { Camera } from "../api/types";
import { usePageVisible } from "../lib/hooks";
import { connectionOf, formatTime } from "../lib/status";

const MAX_RETRY_DELAY = 10_000;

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

export function LiveView({ camera }: { camera: Camera }) {
  const stage = useRef<HTMLDivElement>(null);
  const reconnect = useReconnect(camera.id);
  const pageVisible = usePageVisible();
  const { runtime } = camera;

  if (camera.status === "online" && runtime?.connected) {
    return (
      <div className="live" ref={stage}>
        {pageVisible && (
          <MjpegImage key={runtime.stream_version} camera={camera} version={runtime.stream_version} />
        )}
        <button
          type="button"
          className="icon-button live-fullscreen"
          aria-label="全螢幕"
          onClick={() =>
            void (document.fullscreenElement ? document.exitFullscreen() : stage.current?.requestFullscreen())
          }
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
