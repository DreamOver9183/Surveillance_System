import { useEffect, useState } from "react";
import Building3DPreview from "./components/Building3DPreview.jsx";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const emptyForm = {
  name: "",
  status: "online",
  location: "",
  ip_address: "",
  mac_address: "",
  serial_number: "",
  model: "",
  manufacturer: "",
  manufacture_date: "",
  warranty_expiry: "",
};

function Field({ label, name, value, onChange, type = "text" }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input type={type} name={name} value={value} onChange={onChange} required />
    </label>
  );
}

function buildDeviceStreamUrl(deviceId) {
  return deviceId ? `${API_BASE_URL}/api/devices/${deviceId}/stream` : "";
}

function buildDeviceSnapshotUrl(deviceId) {
  return deviceId ? `${API_BASE_URL}/api/devices/${deviceId}/snapshot` : "";
}

export default function App() {
  const [devices, setDevices] = useState([]);
  const [form, setForm] = useState({ ...emptyForm });
  const [editingId, setEditingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState("");
  const [selectedFloor, setSelectedFloor] = useState("F15");
  const [cameraStatus, setCameraStatus] = useState("尚未啟用監看畫面");
  const [cameraError, setCameraError] = useState("");
  const [previewEnabled, setPreviewEnabled] = useState(false);
  const [monitoredDeviceId, setMonitoredDeviceId] = useState(null);
  const [detectionUpdating, setDetectionUpdating] = useState(false);
  const [cameraSummary, setCameraSummary] = useState(null);

  async function loadDevices() {
    setLoading(true);
    try {
      const response = await fetch(`${API_BASE_URL}/api/devices`);
      if (!response.ok) {
        throw new Error("讀取裝置資料失敗");
      }
      const data = await response.json();
      setDevices(data);
    } catch (error) {
      setMessage(error.message || "讀取裝置資料失敗");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDevices();
  }, []);

  useEffect(() => {
    if (!devices.length) {
      setMonitoredDeviceId(null);
      return;
    }

    setMonitoredDeviceId((current) =>
      current && devices.some((device) => device.id === current) ? current : devices[0].id,
    );
  }, [devices]);

  const monitoredDevice = devices.find((device) => device.id === monitoredDeviceId) || null;
  const monitoredDeviceCanStream = monitoredDevice?.status === "online";

  useEffect(() => {
    if (!monitoredDevice) {
      setCameraStatus("尚未選擇監看裝置");
      setPreviewEnabled(false);
      return;
    }

    if (!previewEnabled) {
      if (monitoredDevice.status === "online") {
        setCameraStatus(`待命中：${monitoredDevice.name}`);
      } else {
        setCameraStatus(`${monitoredDevice.name} 目前不可監看`);
      }
    }
  }, [monitoredDevice, previewEnabled]);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function startEdit(device) {
    setEditingId(device.id);
    setForm({
      name: device.name,
      status: device.status,
      location: device.location,
      ip_address: device.ip_address,
      mac_address: device.mac_address,
      serial_number: device.serial_number,
      model: device.model,
      manufacturer: device.manufacturer,
      manufacture_date: device.manufacture_date,
      warranty_expiry: device.warranty_expiry,
    });
    setMessage(`正在編輯 ${device.name}`);
  }

  function resetForm() {
    setEditingId(null);
    setForm({ ...emptyForm });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setMessage("");

    const url = editingId
      ? `${API_BASE_URL}/api/devices/${editingId}`
      : `${API_BASE_URL}/api/devices`;
    const method = editingId ? "PUT" : "POST";

    try {
      const response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "操作失敗");
      }

      setMessage(editingId ? "裝置已更新" : "裝置已新增");
      resetForm();
      await loadDevices();
    } catch (error) {
      setMessage(error.message || "操作失敗");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(deviceId) {
    if (!window.confirm("確定要刪除這台裝置嗎？")) {
      return;
    }

    try {
      const response = await fetch(`${API_BASE_URL}/api/devices/${deviceId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        throw new Error("刪除失敗");
      }

      if (editingId === deviceId) {
        resetForm();
      }
      if (monitoredDeviceId === deviceId) {
        setPreviewEnabled(false);
      }

      setMessage("裝置已刪除");
      await loadDevices();
    } catch (error) {
      setMessage(error.message || "刪除失敗");
    }
  }

  function startPreview(device = monitoredDevice) {
    if (!device) {
      setCameraStatus("請先選擇要監看的裝置");
      return;
    }

    if (device.status !== "online") {
      setPreviewEnabled(false);
      setCameraError("");
      setCameraStatus(`${device.name} 目前不可監看`);
      return;
    }

    setMonitoredDeviceId(device.id);
    setCameraError("");
    setPreviewEnabled(true);
    setCameraStatus(`${device.name} 監看中 | 獨立 IP Camera: ${device.ip_address}`);
  }

  function stopPreview() {
    setPreviewEnabled(false);
    setCameraError("");
    setCameraStatus("監看畫面已停止");
  }

  function handlePreviewError() {
    setCameraError("IP Camera 服務無法連線，請檢查 start_ip_camera_service.ps1");
    setCameraStatus("目前無法顯示 IP Camera 畫面");
  }

  function handlePreviewLoad() {
    setCameraError("");
    if (monitoredDevice) {
      setCameraStatus(`${monitoredDevice.name} 監看中 | 獨立 IP Camera: ${monitoredDevice.ip_address}`);
    }
  }

  async function toggleFaceDetection(enabled) {
    if (!monitoredDevice) {
      return;
    }

    setDetectionUpdating(true);
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/devices/${monitoredDevice.id}/face-detection`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ enabled }),
        },
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "切換人臉偵測失敗");
      }

      setDevices((current) =>
        current.map((device) =>
          device.id === monitoredDevice.id
            ? { ...device, face_detection_enabled: enabled }
            : device,
        ),
      );
      setCameraStatus(
        `${monitoredDevice.name} 監看中 | 人臉偵測：${enabled ? "開啟" : "關閉"}`,
      );
    } catch (error) {
      setCameraError(error.message || "切換人臉偵測失敗");
    } finally {
      setDetectionUpdating(false);
    }
  }

  async function loadCameraSummary() {
    try {
      const response = await fetch(`${API_BASE_URL}/api/ai/camera-summary`);
      if (!response.ok) return;
      const data = await response.json();
      setCameraSummary(data);
    } catch (e) {
      // ignore
    }
  }

  useEffect(() => {
    let timer = null;
    if (monitoredDeviceId) {
      loadCameraSummary();
      timer = setInterval(loadCameraSummary, 2000);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [monitoredDeviceId]);

  return (
    <div className="page-shell">
      <header className="hero">
        <div>
          <h1>建築物監視器管理系統</h1>
        </div>
        <div className="hero-card">
          <div className="metric">
            <strong>{devices.length}</strong>
            <span>裝置總數</span>
          </div>
          <div className="metric">
            <strong>{devices.filter((device) => device.status === "online").length}</strong>
            <span>線上裝置</span>
          </div>
        </div>
      </header>

      <section className="panel camera-panel">
        <div className="panel-heading">
          <div>
            <h2>攝影機即時監看</h2>
          </div>
          <div className="camera-actions">
            <button
              className="primary-button"
              type="button"
              onClick={() => startPreview()}
              disabled={!monitoredDevice || !monitoredDeviceCanStream}
            >
              {monitoredDeviceCanStream ? "啟用目前裝置畫面" : "目前裝置不可監看"}
            </button>
            <button className="ghost-button" type="button" onClick={stopPreview}>
              停止畫面
            </button>
            <button className="ghost-button" type="button" onClick={loadDevices}>
              重新整理
            </button>
            <button
              className="ghost-button"
              type="button"
              onClick={() => toggleFaceDetection(!(monitoredDevice?.face_detection_enabled ?? false))}
              disabled={!monitoredDevice || !monitoredDeviceCanStream || detectionUpdating}
            >
              {monitoredDevice?.face_detection_enabled ? "關閉人臉偵測" : "開啟人臉偵測"}
            </button>
          </div>
        </div>

        <div className="camera-layout">
          <div className="camera-stage">
            {previewEnabled && monitoredDeviceCanStream ? (
              <img
                className="camera-video"
                src={buildDeviceStreamUrl(monitoredDevice.id)}
                alt={monitoredDevice?.name || "攝影機監看畫面"}
                onLoad={handlePreviewLoad}
                onError={handlePreviewError}
              />
            ) : null}

            {!previewEnabled ? (
              <div className="camera-overlay">
                <strong>{monitoredDevice ? monitoredDevice.name : "請先選擇監看裝置"}</strong>
                <span>
                  {monitoredDevice
                    ? monitoredDeviceCanStream
                      ? "按下啟用目前裝置畫面後，前端會透過後端 API 取得即時串流。"
                      : `此裝置目前狀態為 ${monitoredDevice.status}，因此不顯示監看畫面。`
                    : "請先從右側選單挑選要監看的攝影機。"}
                </span>
              </div>
            ) : null}
          </div>

          <div className="camera-sidebar">
            <div className="camera-meta">
              <p className="camera-label">目前監看裝置</p>
              <p className="camera-status">
                {monitoredDevice ? monitoredDevice.name : "尚未選擇監看裝置"}
              </p>
              {monitoredDevice ? (
                <p className="camera-note">
                  {monitoredDevice.location} | {monitoredDevice.ip_address}
                </p>
              ) : null}
            </div>

            <label className="field">
              <span>切換監看裝置</span>
              <select
                aria-label="切換監看裝置"
                value={monitoredDeviceId ?? ""}
                onChange={(event) => {
                  setMonitoredDeviceId(Number(event.target.value));
                  setPreviewEnabled(false);
                }}
              >
                {devices.length ? (
                  devices.map((device) => (
                    <option key={device.id} value={device.id}>
                      {device.name}
                    </option>
                  ))
                ) : (
                  <option value="">沒有可用裝置</option>
                )}
              </select>
            </label>

            <div className="camera-meta">
              <p className="camera-label">目前狀態</p>
              <p className="camera-status">{cameraStatus}</p>
            </div>

            {cameraError ? <p className="camera-error">{cameraError}</p> : null}

            {/* Right-side info panel showing labels previously overlaid on video */}
            <div className="info-panel">
              <div className="info-row">
                <span className="info-key">裝置</span>
                <span className="info-val">{monitoredDevice ? monitoredDevice.name : "—"}</span>
              </div>
              <div className="info-row">
                <span className="info-key">人臉偵測</span>
                <span className="info-val">{monitoredDevice ? (monitoredDevice.face_detection_enabled ? "開啟" : "關閉") : "—"}</span>
              </div>
              <div className="info-row">
                <span className="info-key">RTSP</span>
                <span className="info-val small">{cameraSummary?.rtsp_url ?? monitoredDevice?.rtsp_url ?? "—"}</span>
              </div>
              <div className="info-row">
                <span className="info-key">Faces</span>
                <span className="info-val">{cameraSummary && monitoredDevice ? (cameraSummary.devices?.find((d) => d.id === monitoredDevice.id)?.face_count ?? "—") : "—"}</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <Building3DPreview
        devices={devices}
        selectedDevice={monitoredDevice}
        snapshotUrl={monitoredDevice ? buildDeviceSnapshotUrl(monitoredDevice.id) : ""}
        selectedFloor={selectedFloor}
        onFloorSelect={setSelectedFloor}
      />

      <main className="content-grid">
        <section className="panel form-panel">
          <div className="panel-heading">
            <h2>{editingId ? "編輯" : "新增"}</h2>
            {editingId ? (
              <button className="ghost-button" type="button" onClick={resetForm}>
                取消
              </button>
            ) : null}
          </div>

          <form className="device-form" onSubmit={handleSubmit}>
            <Field label="名稱" name="name" value={form.name} onChange={handleChange} />

            <label className="field">
              <span>狀態</span>
              <select name="status" value={form.status} onChange={handleChange}>
                <option value="online">online</option>
                <option value="offline">offline</option>
                <option value="maintenance">maintenance</option>
              </select>
            </label>

            <Field label="位置" name="location" value={form.location} onChange={handleChange} />
            <Field label="IP" name="ip_address" value={form.ip_address} onChange={handleChange} />
            <Field label="MAC" name="mac_address" value={form.mac_address} onChange={handleChange} />
            <Field label="SN" name="serial_number" value={form.serial_number} onChange={handleChange} />
            <Field label="型號" name="model" value={form.model} onChange={handleChange} />
            <Field label="製造商" name="manufacturer" value={form.manufacturer} onChange={handleChange} />
            <Field
              label="製造日期"
              name="manufacture_date"
              value={form.manufacture_date}
              onChange={handleChange}
              type="date"
            />
            <Field
              label="保固到期"
              name="warranty_expiry"
              value={form.warranty_expiry}
              onChange={handleChange}
              type="date"
            />

            <button className="primary-button" type="submit" disabled={submitting}>
              {submitting ? "送出中..." : editingId ? "更新" : "新增"}
            </button>
          </form>

          {message ? <p className="message">{message}</p> : null}
        </section>

        <section className="panel table-panel">
        <div className="panel-heading">
          <div>
            <h2>攝影機清單</h2>
          </div>
          <button className="ghost-button" type="button" onClick={loadDevices}>
            重新整理
          </button>
        </div>

        {loading ? (
          <p className="empty-state">載入裝置資料中...</p>
        ) : devices.length === 0 ? (
          <p className="empty-state">目前沒有攝影機資料</p>
        ) : (
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>名稱</th>
                  <th>狀態</th>
                  <th>位置</th>
                  <th>IP</th>
                  <th>MAC</th>
                  <th>SN</th>
                  <th>型號</th>
                  <th>製造商</th>
                  <th>製造日期</th>
                  <th>保固到期</th>
                  <th>保固狀態</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {devices.map((device) => (
                  <tr key={device.id}>
                    <td>{device.name}</td>
                    <td>
                      <span className={`status-pill status-${device.status}`}>{device.status}</span>
                    </td>
                    <td>{device.location}</td>
                    <td>{device.ip_address}</td>
                    <td>{device.mac_address}</td>
                    <td>{device.serial_number}</td>
                    <td>{device.model}</td>
                    <td>{device.manufacturer}</td>
                    <td>{device.manufacture_date}</td>
                    <td>{device.warranty_expiry}</td>
                    <td>{device.warranty_status}</td>
                    <td>
                      <div className="action-group">
                        <button
                          className="table-button watch"
                          type="button"
                          onClick={() => startPreview(device)}
                        >
                          {device.status === "online" ? "監看畫面" : "不可監看"}
                        </button>
                        <button className="table-button" type="button" onClick={() => startEdit(device)}>
                          編輯
                        </button>
                        <button
                          className="table-button danger"
                          type="button"
                          onClick={() => handleDelete(device.id)}
                        >
                          刪除
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      </main>
    </div>
  );
}
