import { Link2, MonitorPlay, Pencil, Plus } from "lucide-react";
import { type FormEvent, useId, useState } from "react";
import { Link } from "react-router-dom";
import { messageOf } from "../../api/errors";
import { useSaveDevice } from "../../api/queries";
import { type Camera, type Device, toInput } from "../../api/types";
import { ConnectionLabel } from "../../components/StatusLabel";
import { useToast } from "../../components/Toast";
import type { CameraMeta, Metadata } from "./types";

interface Props {
  camera: CameraMeta;
  device: Camera | undefined;
  devices: Camera[];
  metadata: Metadata;
  onEdit: (device: Device) => void;
  onCreate: () => void;
}

export function PropertyPanel({ camera, device, devices, metadata, onEdit, onCreate }: Props) {
  return (
    <>
      {device ? (
        <>
          <dl className="facts">
            <Fact label="裝置" value={device.name} />
            <div>
              <dt>連線狀態</dt>
              <dd>
                <ConnectionLabel camera={device} />
              </dd>
            </div>
            <Fact label="位置" value={device.location} />
            <Fact label="IP 位址" value={device.ip_address} />
          </dl>
          <div className="detail-actions">
            <Link className="button button-primary" to={`/?camera=${device.id}`}>
              <MonitorPlay aria-hidden />
              開啟監看
            </Link>
            <button type="button" className="button" onClick={() => onEdit(device)}>
              <Pencil aria-hidden />
              編輯裝置
            </button>
          </div>
        </>
      ) : (
        <LinkDevice camera={camera} devices={devices} metadata={metadata} onCreate={onCreate} />
      )}
      <section className="ifc">
        <h3>建築模型中的資料</h3>
        <dl className="facts">
          <Fact label="編號" value={camera.cameraId} />
          <Fact label="樓層" value={camera.floor} />
          <Fact label="安裝位置" value={camera.installLocation} />
          <Fact label="IP 位址" value={camera.ipAddress} />
          <Fact label="RTSP 網址" value={camera.rtspUrl} />
          <Fact label="型號" value={camera.model} />
          <Fact label="解析度" value={camera.resolution} />
        </dl>
      </section>
    </>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{value || "—"}</dd>
    </div>
  );
}

type LinkProps = Pick<Props, "camera" | "devices" | "metadata" | "onCreate">;

function LinkDevice({ camera, devices, metadata, onCreate }: LinkProps) {
  const [deviceId, setDeviceId] = useState("");
  const save = useSaveDevice();
  const toast = useToast();
  const id = useId();
  const names = new Map(metadata.cameras.map((item) => [item.globalId, item.name]));

  async function link(event: FormEvent) {
    event.preventDefault();
    const device = devices.find((item) => String(item.id) === deviceId);
    if (!device) return;
    try {
      // 成功後這個元件會先消失，因此不能用 mutate 的 onSuccess
      await save.mutateAsync({ id: device.id, input: { ...toInput(device), bim_global_id: camera.globalId } });
      toast(`已將「${device.name}」連結到 ${camera.name}`);
    } catch {
      // 由 save.isError 顯示
    }
  }

  return (
    <section className="link-device">
      <p>這個位置還沒有連結裝置，因此看不到即時狀態。</p>
      <form onSubmit={link}>
        <label htmlFor={id}>連結既有裝置</label>
        <div className="field-row">
          <select id={id} value={deviceId} onChange={(event) => setDeviceId(event.target.value)}>
            <option value="">選擇裝置</option>
            {devices.map((device) => {
              const owner = device.bim_global_id && (names.get(device.bim_global_id) ?? null);
              return (
                <option key={device.id} value={device.id} disabled={Boolean(owner)}>
                  {device.name}
                  {owner && `（已連結 ${owner}）`}
                </option>
              );
            })}
          </select>
          <button type="submit" className="button" disabled={!deviceId || save.isPending}>
            <Link2 aria-hidden />
            連結
          </button>
        </div>
      </form>
      {save.isError && (
        <p className="notice notice-bad" role="alert">
          {messageOf(save.error)}
        </p>
      )}
      <button type="button" className="button" onClick={onCreate}>
        <Plus aria-hidden />
        用模型資料建立裝置
      </button>
    </section>
  );
}
