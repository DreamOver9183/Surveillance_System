# Smart Building IFC 3D Viewer

以 React + Three.js（R3F）實作的單頁 3D 檢視器，載入 `smart_building.glb` 與 `metadata.json`，提供樓層隔離、牆面顯示模式切換、攝影機點選與屬性面板。

## 快速啟動

1. 產生 `public/smart_building.glb` 與 `public/metadata.json`（一次性）

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r tools/requirements.txt
python tools/convert_ifc.py
```

2. 安裝前端依賴並啟動

```bash
npm install
npm run dev
```

3. 開啟終端機顯示的網址（通常是 `http://localhost:5173`，若埠被占用會自動改成 5174/5175...）

## 目前亮點

- 使用 `fetch('/metadata.json')` + `Suspense`，確保資料就緒後再渲染場景。
- `useGLTF('/smart_building.glb')` 載入模型，並處理 IFC Z-up 與 three.js Y-up 差異：`rotation={[-Math.PI / 2, 0, 0]}`。
- 左側樓層列表以 `storeys.elevation` 數值排序（由高到低），可做隔離/還原顯示。
- 右下角可切換牆面模式：`Solid` / `Translucent` / `Wireframe`（只影響牆面）。
- 點選攝影機可開啟屬性面板，顯示 `CameraID`、`Floor`、`Model`、`IPAddress`、`RTSPUrl`、`Resolution`、`InstallLocation`，且 `RTSPUrl` 以 monospace 呈現。
- 點空白處或非攝影機會清除選取並關閉面板；選中攝影機有 emissive 高亮。
