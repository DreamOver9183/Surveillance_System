import type { WallMode } from "./types";
import { useViewStore } from "./viewStore";

const MODES: { value: WallMode; label: string }[] = [
  { value: "solid", label: "實體" },
  { value: "translucent", label: "半透明" },
  { value: "wireframe", label: "線框" },
];

export function ViewControls() {
  const { wallMode, setWallMode } = useViewStore();
  return (
    <div className="filters viewer-controls" role="group" aria-label="牆面顯示方式">
      {MODES.map(({ value, label }) => (
        <button key={value} type="button" aria-pressed={wallMode === value} onClick={() => setWallMode(value)}>
          {label}
        </button>
      ))}
    </div>
  );
}
