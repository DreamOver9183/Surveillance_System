import { Component, lazy, type ReactNode, Suspense, useMemo } from "react";
import { messageOf } from "../api/errors";
import { useCameras } from "../api/queries";
import type { Camera } from "../api/types";
import { DetailSurface } from "../components/DetailSurface";
import { EmptyState, LoadState, StaleBanner } from "../components/States";
import { useDeviceDialogs } from "../features/cameras/useDeviceDialogs";
import { FloorSidebar } from "../features/building/FloorSidebar";
import { PropertyPanel } from "../features/building/PropertyPanel";
import type { CameraMeta } from "../features/building/types";
import { useBuilding } from "../features/building/useBuilding";
import { useViewStore } from "../features/building/viewStore";
import { connectionOf } from "../lib/status";

const BuildingViewer = lazy(() => import("../features/building/BuildingViewer"));

export function BuildingPage() {
  const query = useCameras();
  const building = useBuilding();
  const dialogs = useDeviceDialogs();
  const { selectedGlobalId, select } = useViewStore();

  const devices = query.cameras;
  const linked = useMemo(
    () => new Map((devices ?? []).flatMap((device) => (device.bim_global_id ? [[device.bim_global_id, device]] : [])) as [string, Camera][]),
    [devices],
  );
  // 狀態每 2 秒更新一次；內容沒變時沿用同一個 Map，避免重畫 3D
  const toneKey = JSON.stringify([...linked].map(([id, device]) => [id, connectionOf(device).tone]));
  const tones = useMemo(() => new Map(JSON.parse(toneKey)) as Map<string, ReturnType<typeof connectionOf>["tone"]>, [toneKey]);

  const metadata = building.data;
  const selected = metadata?.cameras.find((camera) => camera.globalId === selectedGlobalId);

  const createFrom = (camera: CameraMeta) =>
    dialogs.create({
      name: camera.cameraId || camera.name,
      location: `${camera.floor} ${camera.installLocation}`.trim(),
      ip_address: camera.ipAddress,
      model: camera.model,
      rtsp_url: camera.rtspUrl,
      bim_global_id: camera.globalId,
    });

  let content: ReactNode;
  if (building.isError) {
    content = (
      <EmptyState title="無法載入建築物">
        <p>{messageOf(building.error)}</p>
        <button type="button" className="button" onClick={() => void building.refetch()} disabled={building.isFetching}>
          {building.isFetching ? "重試中" : "重試"}
        </button>
      </EmptyState>
    );
  } else if (!metadata || !devices) {
    content = <LoadState query={query} />;
  } else {
    content = (
      <div className="building">
        <FloorSidebar metadata={metadata} linked={linked} />
        <div className="viewer">
          <ChunkBoundary>
            <Suspense fallback={<p className="viewer-message loading">正在載入 3D 模型…</p>}>
              <BuildingViewer metadata={metadata} tones={tones} />
            </Suspense>
          </ChunkBoundary>
        </div>
      </div>
    );
  }

  return (
    <>
      <main className="page page-fill">
        <header className="page-header">
          <h1>3D 樓層</h1>
        </header>
        <StaleBanner query={query} />
        {content}
      </main>
      <DetailSurface
        narrow
        title={selected?.name ?? null}
        onClose={() => select(null)}
        frozen={dialogs.element !== null}
        empty={<p className="side-empty">點選模型或清單中的攝影機，在這裡查看狀態。</p>}
      >
        {selected && metadata && devices && (
          <PropertyPanel
            key={selected.globalId}
            camera={selected}
            device={linked.get(selected.globalId)}
            devices={devices}
            metadata={metadata}
            onEdit={dialogs.edit}
            onCreate={() => createFrom(selected)}
          />
        )}
      </DetailSurface>
      {dialogs.element}
    </>
  );
}

/** 3D 程式碼下載失敗，例如前端剛更新、舊檔案已不存在。 */
class ChunkBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="viewer-message" role="alert">
        <h2>無法載入 3D 檢視器</h2>
        <p>系統可能剛更新，請重新整理頁面。樓層清單仍可使用。</p>
        <button type="button" className="button" onClick={() => location.reload()}>
          重新整理
        </button>
      </div>
    );
  }
}
