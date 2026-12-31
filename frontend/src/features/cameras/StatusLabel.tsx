import { CircleCheck, CircleMinus, Loader, TriangleAlert, Wrench } from "lucide-react";
import type { Camera } from "../../api/types";
import { connectionOf } from "../../lib/status";

const ICONS = { ok: CircleCheck, busy: Loader, bad: TriangleAlert, idle: CircleMinus };

/** 狀態一律同時用圖示、文字與顏色表示。 */
export function ConnectionLabel({ camera }: { camera: Camera }) {
  const { tone, label } = connectionOf(camera);
  const Icon = camera.status === "maintenance" ? Wrench : ICONS[tone];
  return (
    <span className={`status status-${tone}`}>
      <Icon aria-hidden />
      {label}
    </span>
  );
}
