# 建築物監視器管理系統

這是一個以 FastAPI + React + PostgreSQL 建構的攝影機監視系統，主要功能包含裝置管理、RTSP 串流監看、人臉偵測切換，以及 MCP 工具入口。專案目前的 MCP 使用方式以本地端連線為主，Gemini CLI 直接連到本機後端的 `/mcp`，不再依賴 ngrok。

## 功能

- FastAPI 後端 API
- React + Vite 前端
- PostgreSQL 資料庫
- Docker Compose 一鍵啟動
- 後端直接讀取 RTSP，預設來源為 `rtsp://localhost:554/live`
- 網頁可切換人臉偵測
- 使用 YOLO face 模型進行人臉偵測
- 串流畫面保留框線與置信度，文字資訊改顯示在右側資訊區
- 提供 MCP Server，供外部工具查詢攝影機與偵測摘要

## 啟動方式

```powershell
cd D:\NUTC_Laptop\1142_laptop\surveillance_system
docker compose up --build -d
```

啟動完成後可開啟：

- 前端：`http://localhost:3000`
- 後端 API：`http://localhost:8000`
- Swagger：`http://localhost:8000/docs`

如需完整重建資料庫，可先執行：

```powershell
docker compose down -v
docker compose up --build -d
```

## 系統流程

1. 前端載入裝置清單並顯示在頁面左側。
2. 使用者選擇攝影機後，前端透過後端 `/api/devices/{id}/stream` 顯示 MJPEG 串流。
3. 後端從 RTSP 來源讀取影像，並依裝置設定決定是否啟用人臉偵測。
4. 偵測結果會更新到串流服務，前端右側資訊面板則透過 `/api/ai/camera-summary` 顯示目前的 RTSP、偵測狀態與人臉數量。

## 串流架構

- RTSP 來源預設為 `rtsp://localhost:554/live`
- Docker 內 backend 透過 `host.docker.internal:554/live` 讀取主機 RTSP
- 前端不直接讀 RTSP，而是向 backend 取得影像：
  - `/api/devices/{id}/stream`
  - `/api/devices/{id}/snapshot`

## 人臉偵測

- 使用 YOLO face 模型
- 可由前端按鈕開啟或關閉
- 偵測時只在影像上繪製框線與置信度
- 監看裝置的名稱、RTSP、偵測狀態與 Faces 數量顯示在右側資訊區

## MCP Server

- MCP 入口掛在 `/mcp`
- 另外保留 `/api/mcp` 作為 JSON-RPC 相容橋接
- 現有工具：
  - `list_camera_status`
  - `get_camera_info`
  - `create_camera`
  - `delete_camera`
  - `get_face_detection_summary`
- 工具資料來源來自資料庫與串流服務的即時摘要
- Gemini CLI 的本機設定檔目前指向 `http://localhost:8000/mcp/`，可直接讀取本地端 MCP

## ADK Agent

本專案另外提供一個 ADK Agent，用來透過自然語言操作攝影機管理功能。

### 本機測試流程

1. 先啟動本專案的後端與資料庫：

```powershell
docker compose up --build -d
```

2. 建立 Python 3.11 虛擬環境並安裝 ADK：

```powershell
cd camera_agent
uv venv .venv --python 3.11
uv pip install -r requirements.txt
```

3. 複製 `camera_agent/.env.example` 為 `.env`，並填入 `GOOGLE_API_KEY`。

4. 啟動 ADK Web：

```powershell
adk web camera_agent
```

如果想把 Agent 也放進 Docker Compose，請先設定根目錄的 `GOOGLE_API_KEY`，再用：

```powershell
docker compose --profile agent up --build -d
```

Agent Web UI 預設會開在 `http://localhost:8501`。

### Agent 行為

- 只處理攝影機管理相關需求
- 可查詢攝影機清單、指定攝影機狀態、建立攝影機、刪除攝影機
- 會連到本專案的 MCP server (`/mcp`)
- 使用 Gemini 3.1 Flash-Lite，API key 透過環境變數提供

## week13 Smart Building IFC 3D Viewer

另外在 [week13_smartbuilding-lab](week13_smartbuilding-lab) 目錄中，已建立一個以 React + Three.js（R3F）實作的單頁 3D 檢視器，載入 `smart_building.glb` 與 `metadata.json`，提供樓層隔離、牆面顯示模式切換、攝影機點選與屬性面板。

### 快速啟動

1. 產生 `public/smart_building.glb` 與 `public/metadata.json`（一次性）

```powershell
cd D:\NUTC_Laptop\1142_laptop\surveillance_system\week13_smartbuilding-lab
python -m venv .venv
.venv\Scripts\activate
pip install -r tools/requirements.txt
python tools/convert_ifc.py
```

2. 安裝前端依賴並啟動

```powershell
npm install
npm run dev
```

3. 開啟終端機顯示的網址（通常是 `http://localhost:5173`，若埠被占用會自動改成其他可用埠）

### 目前亮點

- 使用 `fetch('/metadata.json')` + `Suspense`，確保資料就緒後再渲染場景。
- `useGLTF('/smart_building.glb')` 載入模型，並處理 IFC Z-up 與 three.js Y-up 差異。
- 左側樓層列表以 `storeys.elevation` 數值排序（由高到低），可做隔離/還原顯示。
- 右下角可切換牆面模式：`Solid` / `Translucent` / `Wireframe`（只影響牆面）。
- 點選攝影機可開啟屬性面板，顯示 `CameraID`、`Floor`、`Model`、`IPAddress`、`RTSPUrl`、`Resolution`、`InstallLocation`。
- 點空白處或非攝影機會清除選取並關閉面板；選中攝影機有 emissive 高亮。

## 主要檔案

- 後端串流核心：`backend/app/streaming.py`
- 後端監控摘要：`backend/app/monitoring.py`
- 後端 API 與 MCP 入口：`backend/app/main.py`
- MCP 工具實作：`backend/app/mcp_server.py`
- 前端畫面：`frontend/src/App.jsx`
- 前端樣式：`frontend/src/styles.css`
- week13 3D 檢視器：`week13_smartbuilding-lab/src/App.tsx`
- week13 3D 模型元件：`week13_smartbuilding-lab/src/components/BuildingModel.tsx`
- week13 樓層側欄：`week13_smartbuilding-lab/src/components/FloorSidebar.tsx`
- week13 屬性面板：`week13_smartbuilding-lab/src/components/PropertyPanel.tsx`
- week13 牆面控制：`week13_smartbuilding-lab/src/components/ViewControls.tsx`
- Docker 設定：`docker-compose.yml`

## 備註

- 若畫面沒有更新，通常需要重新 build Docker image，因為前端是由 nginx 提供靜態檔案。
- 若資料庫 volume 與 PostgreSQL 版本不相容，可先用 `docker compose down -v` 清除後再重建。
- week13 專案目前已轉出 GLB 與 metadata，若要重新生成，請重新執行 `week13_smartbuilding-lab/tools/convert_ifc.py`。
