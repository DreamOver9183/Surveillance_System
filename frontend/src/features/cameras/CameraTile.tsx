import { ScanFace } from "lucide-react";
import { useRef } from "react";
import type { Camera } from "../../api/types";
import { useInView, usePageVisible, useSnapshot } from "../../lib/hooks";
import { connectionOf, formatTime } from "../../lib/status";
import { ConnectionLabel } from "./StatusLabel";

interface Props {
  camera: Camera;
  selected: boolean;
  onSelect: () => void;
}

export function CameraTile({ camera, selected, onSelect }: Props) {
  const ref = useRef<HTMLButtonElement>(null);
  const inView = useInView(ref);
  const pageVisible = usePageVisible();
  const { runtime } = camera;
  const live = camera.status === "online" && Boolean(runtime?.connected);
  const image = useSnapshot(camera.id, runtime?.stream_version, live && inView && pageVisible);
  const { group } = connectionOf(camera);

  return (
    <button
      ref={ref}
      type="button"
      className={`tile tile-${group}`}
      aria-pressed={selected}
      onClick={onSelect}
    >
      <span className={live ? "tile-screen" : "tile-screen tile-aged"}>
        {image && <img src={image} alt="" />}
        {!live && runtime?.last_frame_at && camera.status === "online" && (
          <span className="tile-stamp">最後畫面 {formatTime(runtime.last_frame_at)}</span>
        )}
        {live && runtime?.detector_status === "running" && (
          <span className="tile-faces">
            <ScanFace aria-hidden />
            人臉 {runtime.face_count ?? "—"}
          </span>
        )}
      </span>
      <span className="tile-caption">
        <span className="tile-name">{camera.name}</span>
        <ConnectionLabel camera={camera} />
        <span className="tile-place">{camera.location}</span>
      </span>
    </button>
  );
}
