import { TriangleAlert } from "lucide-react";
import { messageOf } from "../../api/errors";
import { useSetDetection } from "../../api/queries";
import type { Camera } from "../../api/types";

const STATUS_TEXT = { off: "關閉", loading: "正在載入模型", running: "偵測中", error: "偵測失敗" };

export function DetectionControl({ camera }: { camera: Camera }) {
  const mutation = useSetDetection(camera.id);
  const { runtime } = camera;
  const available = camera.status === "online" && runtime !== undefined && runtime.reason !== "no_source";
  const enabled = mutation.isPending ? mutation.variables : (runtime?.face_detection_enabled ?? false);

  return (
    <section className="detection" aria-label="人臉偵測">
      <button
        type="button"
        role="switch"
        aria-checked={enabled}
        className="switch"
        disabled={(!available && !enabled) || mutation.isPending}
        onClick={() => mutation.mutate(!enabled)}
      >
        人臉偵測
      </button>
      <dl>
        <div>
          <dt>偵測狀態</dt>
          <dd>{STATUS_TEXT[runtime?.detector_status ?? "off"]}</dd>
        </div>
        <div>
          <dt>人臉數</dt>
          <dd className="detection-count">{runtime?.face_count ?? "—"}</dd>
        </div>
      </dl>
      {runtime?.detector_error && (
        <p className="notice notice-bad">
          <TriangleAlert aria-hidden />
          {runtime.detector_error}
        </p>
      )}
      {mutation.isError && (
        <p className="notice notice-bad" role="alert">
          <TriangleAlert aria-hidden />
          {messageOf(mutation.error)}
        </p>
      )}
    </section>
  );
}
