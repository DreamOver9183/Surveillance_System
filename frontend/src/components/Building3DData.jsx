export function buildCameraCards(devices) {
  return devices.map((device, index) => ({
    id: device.id,
    name: device.name,
    location: device.location,
    ipAddress: device.ip_address,
    rtspUrl: device.rtsp_url,
    faceDetectionEnabled: device.face_detection_enabled,
    floorLabel: `F${String(index + 1).padStart(2, "0")}`,
  }));
}

export function buildFloorLabels(count = 15) {
  return Array.from({ length: count }, (_, index) => `F${String(count - index).padStart(2, "0")}`);
}

export function buildViewModes() {
  return [
    { key: "top", label: "俯視" },
    { key: "isometric", label: "斜視" },
    { key: "plan", label: "平面" },
  ];
}
