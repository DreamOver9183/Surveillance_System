export type DeviceStatus = "online" | "offline" | "maintenance";

export interface Device {
  id: number;
  name: string;
  status: DeviceStatus;
  location: string;
  ip_address: string;
  mac_address: string;
  serial_number: string;
  model: string;
  manufacturer: string;
  manufacture_date: string;
  warranty_expiry: string;
  warranty_status: string;
  /** 裝置自己的來源，密碼已遮蔽；null 代表沿用共用來源 */
  rtsp_url: string | null;
  /** 實際使用的來源，密碼已遮蔽；null 代表沒有任何來源 */
  effective_rtsp_url: string | null;
  bim_global_id: string | null;
}

export type DeviceInput = Pick<
  Device,
  | "name"
  | "status"
  | "location"
  | "ip_address"
  | "mac_address"
  | "serial_number"
  | "model"
  | "manufacturer"
  | "manufacture_date"
  | "warranty_expiry"
> & {
  /** 更新時省略代表不變，null 代表清除 */
  rtsp_url?: string | null;
  bim_global_id?: string | null;
};

/** 更新時需要送出完整的必填欄位；RTSP 與 3D 對應省略代表不變。 */
export function toInput(device: Device): DeviceInput {
  const { name, status, location, ip_address, mac_address, serial_number, model, manufacturer } = device;
  const { manufacture_date, warranty_expiry } = device;
  return {
    name, status, location, ip_address, mac_address, serial_number, model, manufacturer,
    manufacture_date, warranty_expiry,
  };
}

export type StreamReason =
  | "not_online"
  | "no_source"
  | "connecting"
  | "unreachable"
  | "disconnected"
  | "stalled"
  | "error";

export interface Runtime {
  id: number;
  connected: boolean;
  reason: StreamReason | null;
  last_frame_at: string | null;
  face_detection_enabled: boolean;
  face_count: number | null;
  detector_status: "off" | "loading" | "running" | "error";
  detector_error: string | null;
  stream_version: string;
}

export interface Summary {
  rtsp_url: string | null;
  devices: Runtime[];
}

/** 裝置資料加上目前的串流狀態；狀態尚未取得時 runtime 為 undefined */
export interface Camera extends Device {
  runtime?: Runtime;
}
