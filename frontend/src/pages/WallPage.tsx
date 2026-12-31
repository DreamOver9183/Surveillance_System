import { Pencil, Plus } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useCameras } from "../api/queries";
import type { Camera } from "../api/types";
import { CameraTile } from "../features/cameras/CameraTile";
import { DetailSurface } from "../components/DetailSurface";
import { DetectionControl } from "../features/cameras/DetectionControl";
import { LiveView } from "../features/cameras/LiveView";
import { SearchField } from "../components/SearchField";
import { EmptyState, LoadState, StaleBanner } from "../components/States";
import { ConnectionLabel } from "../features/cameras/StatusLabel";
import { useDeviceDialogs } from "../features/cameras/useDeviceDialogs";
import { connectionOf, formatTime, type Group, MANAGEMENT_LABELS, matches, sortCameras } from "../lib/status";

const FILTERS: { value: Group | "all"; label: string }[] = [
  { value: "all", label: "全部" },
  { value: "attention", label: "需要處理" },
  { value: "normal", label: "正常" },
  { value: "inactive", label: "未啟用" },
];

export function WallPage() {
  const query = useCameras();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<Group | "all">("all");
  const select = (id: number | null) => setParams(id === null ? {} : { camera: String(id) }, { replace: true });
  const dialogs = useDeviceDialogs();

  const cameras = useMemo(() => sortCameras(query.cameras ?? []), [query.cameras]);
  const found = cameras.filter((camera) => matches(camera, search));
  const visible = found.filter((camera) => filter === "all" || connectionOf(camera).group === filter);

  const selectedId = params.get("camera");
  const selected = cameras.find((camera) => String(camera.id) === selectedId);
  const missing = query.cameras !== undefined && selectedId !== null && !selected;

  return (
    <>
      <main className="page">
        <header className="page-header">
          <h1>監看牆</h1>
          <SearchField value={search} onChange={setSearch} />
          <div className="filters" role="group" aria-label="篩選狀態">
            {FILTERS.map(({ value, label }) => (
              <button key={value} type="button" aria-pressed={filter === value} onClick={() => setFilter(value)}>
                {label}{" "}
                <span className="count">
                  {value === "all"
                    ? found.length
                    : found.filter((camera) => connectionOf(camera).group === value).length}
                </span>
              </button>
            ))}
          </div>
        </header>
        <StaleBanner query={query} />
        {!query.cameras ? (
          <LoadState query={query} />
        ) : cameras.length === 0 ? (
          <EmptyState title="還沒有攝影機">
            <p>新增第一台攝影機後，畫面會顯示在這裡。</p>
            <button type="button" className="button button-primary" onClick={() => dialogs.create()}>
              <Plus aria-hidden />
              新增攝影機
            </button>
          </EmptyState>
        ) : visible.length === 0 ? (
          <EmptyState title="沒有符合條件的攝影機">
            <button
              type="button"
              className="button"
              onClick={() => {
                setSearch("");
                setFilter("all");
              }}
            >
              清除搜尋與篩選
            </button>
          </EmptyState>
        ) : (
          <ul className="wall">
            {visible.map((camera) => (
              <li key={camera.id}>
                <CameraTile camera={camera} selected={camera === selected} onSelect={() => select(camera.id)} />
              </li>
            ))}
          </ul>
        )}
      </main>
      <DetailSurface
        title={selected ? selected.name : missing ? "找不到這台攝影機" : null}
        onClose={() => select(null)}
        frozen={dialogs.element !== null}
        empty={<p className="side-empty">選一台攝影機，在這裡看即時畫面。</p>}
      >
        {selected ? (
          <CameraDetail key={selected.id} camera={selected} onEdit={() => dialogs.edit(selected)} />
        ) : (
          <p>它可能已經被刪除，請從監看牆選擇其他攝影機。</p>
        )}
      </DetailSurface>
      {dialogs.element}
    </>
  );
}

function CameraDetail({ camera, onEdit }: { camera: Camera; onEdit: () => void }) {
  return (
    <>
      <LiveView camera={camera} />
      <DetectionControl camera={camera} />
      <dl className="facts">
        <div>
          <dt>連線狀態</dt>
          <dd>
            <ConnectionLabel camera={camera} />
          </dd>
        </div>
        <div>
          <dt>管理狀態</dt>
          <dd>{MANAGEMENT_LABELS[camera.status]}</dd>
        </div>
        <div>
          <dt>位置</dt>
          <dd>{camera.location}</dd>
        </div>
        <div>
          <dt>IP 位址</dt>
          <dd>{camera.ip_address}</dd>
        </div>
        <div>
          <dt>影像來源</dt>
          <dd>
            {camera.effective_rtsp_url ?? "尚未設定"}
            {camera.effective_rtsp_url && !camera.rtsp_url && "（共用來源）"}
          </dd>
        </div>
        <div>
          <dt>最後畫面</dt>
          <dd>{camera.runtime?.last_frame_at ? formatTime(camera.runtime.last_frame_at) : "—"}</dd>
        </div>
      </dl>
      <button type="button" className="button" onClick={onEdit}>
        <Pencil aria-hidden />
        編輯裝置
      </button>
    </>
  );
}
