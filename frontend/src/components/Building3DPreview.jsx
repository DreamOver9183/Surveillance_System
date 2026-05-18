import { useMemo, useState } from "react";
import { buildCameraCards, buildFloorLabels, buildViewModes } from "./Building3DData.jsx";

function ModeButton({ active, children, onClick }) {
  return (
    <button
      type="button"
      className={`mode-pill${active ? " is-active" : ""}`}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

function PreviewRow({ label, value }) {
  return (
    <div className="preview-row">
      <span className="preview-key">{label}</span>
      <span className="preview-value">{value || "—"}</span>
    </div>
  );
}

export default function Building3DPreview({
  selectedDevice,
  snapshotUrl,
  selectedFloor,
  onFloorSelect,
  devices,
}) {
  const [viewMode, setViewMode] = useState("isometric");

  const floorLabels = useMemo(() => buildFloorLabels(15), []);
  const viewModes = useMemo(() => buildViewModes(), []);
  const cameraCards = useMemo(() => buildCameraCards(devices), [devices]);

  return (
    <section className="panel building-panel">
      <div className="panel-heading">
        <div>
          <h2>建築物 3D 預覽</h2>
          <p className="section-copy">先建立主系統的 3D 整合入口，後續再接入 week13 的完整模型與互動。</p>
        </div>
      </div>

      <div className="building-layout">
        <div className="building-stage">
          <div className="building-stage-header">
            <div>
              <p className="camera-label">快速視角</p>
              <div className="view-mode-group">
                {viewModes.map((mode) => (
                  <ModeButton
                    key={mode.key}
                    active={viewMode === mode.key}
                    onClick={() => setViewMode(mode.key)}
                  >
                    {mode.label}
                  </ModeButton>
                ))}
              </div>
            </div>
            <span className="view-mode-tag">{viewMode === "top" ? "Top View" : viewMode === "plan" ? "Plan View" : "Isometric View"}</span>
          </div>

          <div className={`building-viewport view-${viewMode}`}>
            <div className="building-viewport-grid" />
            <div className="building-viewport-orbit" />
            <div className="building-viewport-center">
              <strong>3D 模組入口</strong>
              <span>
                這裡會接入 week13_smartbuilding-lab 的建築模型、樓層隔離與攝影機點選。
              </span>
            </div>
          </div>

          <div className="floor-strip">
            {floorLabels.map((label) => (
              <button
                key={label}
                type="button"
                className={`floor-chip${selectedFloor === label ? " is-active" : ""}`}
                onClick={() => {
                  onFloorSelect?.(label);
                }}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="camera-chip-grid">
            {cameraCards.slice(0, 6).map((camera) => (
              <button
                key={camera.id}
                type="button"
                className="camera-chip"
                onClick={() => onSelectDevice?.(camera.id)}
              >
                <span>{camera.name}</span>
                <small>{camera.floorLabel}</small>
              </button>
            ))}
          </div>
        </div>

        <aside className="building-sidebar">
          <div className="preview-card">
            <p className="camera-label">快速預覽</p>
            {selectedDevice ? (
              <>
                <div className="preview-image-wrap">
                  {snapshotUrl ? <img className="preview-image" src={snapshotUrl} alt={selectedDevice.name} /> : null}
                </div>
                <div className="preview-meta">
                  <PreviewRow label="樓層" value={selectedFloor} />
                  <PreviewRow label="名稱" value={selectedDevice.name} />
                  <PreviewRow label="位置" value={selectedDevice.location} />
                  <PreviewRow label="IP" value={selectedDevice.ip_address} />
                  <PreviewRow label="RTSP" value={selectedDevice.rtsp_url} />
                  <PreviewRow label="偵測" value={selectedDevice.face_detection_enabled ? "開啟" : "關閉"} />
                </div>
              </>
            ) : (
              <div className="preview-empty">
                <strong>請先從監看清單選擇攝影機</strong>
                <span>選取後會在這裡顯示預覽圖與基本資訊，之後可直接延伸到 3D 點選連動。</span>
              </div>
            )}
          </div>

          <div className="preview-card preview-card-muted">
            <p className="camera-label">整合邊界</p>
            <div className="preview-list">
              <PreviewRow label="入口位置" value="主頁新區塊" />
              <PreviewRow label="資料來源" value="現有 API + snapshot_url" />
              <PreviewRow label="下一步" value="接入樓層選擇與 3D 場景" />
            </div>
          </div>
        </aside>
      </div>
    </section>
  );
}