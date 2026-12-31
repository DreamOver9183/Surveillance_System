import { MonitorPlay, Pencil, Plus, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useCameras } from "../api/queries";
import type { Camera } from "../api/types";
import { DetailSurface } from "../components/DetailSurface";
import { SearchField } from "../components/SearchField";
import { EmptyState, LoadState, StaleBanner } from "../components/States";
import { ConnectionLabel } from "../features/cameras/StatusLabel";
import { useDeviceDialogs } from "../features/cameras/useDeviceDialogs";
import { MANAGEMENT_LABELS, matches } from "../lib/status";

export function DevicesPage() {
  const query = useCameras();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const select = (id: number | null) => setParams(id === null ? {} : { device: String(id) }, { replace: true });
  const dialogs = useDeviceDialogs({ onDeleted: () => select(null) });

  const devices = useMemo(
    () => [...(query.cameras ?? [])].sort((a, b) => a.name.localeCompare(b.name, "zh-Hant", { numeric: true })),
    [query.cameras],
  );
  const visible = devices.filter((device) => matches(device, search));
  const selected = devices.find((device) => String(device.id) === params.get("device"));

  return (
    <>
      <main className="page">
        <header className="page-header">
          <h1>裝置管理</h1>
          <SearchField value={search} onChange={setSearch} />
          <button type="button" className="button button-primary" onClick={() => dialogs.create()}>
            <Plus aria-hidden />
            新增攝影機
          </button>
        </header>
        <StaleBanner query={query} />
        {!query.cameras ? (
          <LoadState query={query} />
        ) : devices.length === 0 ? (
          <EmptyState title="還沒有攝影機">
            <p>按「新增攝影機」登錄第一台裝置。</p>
          </EmptyState>
        ) : visible.length === 0 ? (
          <EmptyState title="沒有符合條件的攝影機">
            <button type="button" className="button" onClick={() => setSearch("")}>
              清除搜尋
            </button>
          </EmptyState>
        ) : (
          <table className="devices">
            <thead>
              <tr>
                <th scope="col">名稱</th>
                <th scope="col">狀態</th>
                <th scope="col">連線</th>
                <th scope="col" className="wide-only">
                  位置
                </th>
                <th scope="col" className="wide-only">
                  IP 位址
                </th>
                <th scope="col" className="wide-only">
                  保固
                </th>
                <th scope="col">
                  <span className="visually-hidden">操作</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((device) => (
                <tr key={device.id} className={device === selected ? "is-selected" : undefined}>
                  <th scope="row">
                    <button type="button" className="link" onClick={() => select(device.id)}>
                      {device.name}
                    </button>
                  </th>
                  <td>{MANAGEMENT_LABELS[device.status]}</td>
                  <td>
                    <ConnectionLabel camera={device} />
                  </td>
                  <td className="wide-only can-wrap">{device.location}</td>
                  <td className="wide-only">{device.ip_address}</td>
                  <td className="wide-only">
                    {device.warranty_expiry}
                    {device.warranty_status === "已過期" && "（已過期）"}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="icon-button"
                      aria-label={`編輯 ${device.name}`}
                      onClick={() => dialogs.edit(device)}
                    >
                      <Pencil aria-hidden />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </main>
      <DetailSurface
        title={selected?.name ?? null}
        onClose={() => select(null)}
        frozen={dialogs.element !== null}
      >
        {selected && (
          <DeviceDetail
            device={selected}
            onEdit={() => dialogs.edit(selected)}
            onDelete={() => dialogs.remove(selected)}
          />
        )}
      </DetailSurface>
      {dialogs.element}
    </>
  );
}

function DeviceDetail({ device, onEdit, onDelete }: { device: Camera; onEdit: () => void; onDelete: () => void }) {
  const facts: [string, string][] = [
    ["位置", device.location],
    ["IP 位址", device.ip_address],
    ["MAC 位址", device.mac_address],
    ["RTSP 網址", device.rtsp_url ?? (device.effective_rtsp_url ? "使用共用來源" : "尚未設定")],
    ["製造商", device.manufacturer],
    ["型號", device.model],
    ["序號", device.serial_number],
    ["製造日期", device.manufacture_date],
    ["保固到期日", `${device.warranty_expiry}（${device.warranty_status}）`],
  ];
  return (
    <>
      <ConnectionLabel camera={device} />
      <dl className="facts">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="detail-actions">
        <Link className="button" to={`/?camera=${device.id}`}>
          <MonitorPlay aria-hidden />
          開啟監看
        </Link>
        <button type="button" className="button" onClick={onEdit}>
          <Pencil aria-hidden />
          編輯
        </button>
        <button type="button" className="button button-danger" onClick={onDelete}>
          <Trash2 aria-hidden />
          刪除
        </button>
      </div>
    </>
  );
}
