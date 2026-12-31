# 建築物監視器管理系統

以 FastAPI、React 與 PostgreSQL 建構的攝影機監看系統，在本機以 Docker Compose 執行。

- **監看牆**：所有攝影機的即時縮圖，異常的排在前面；點選後看大畫面、切換人臉偵測、重新連線。
- **3D 樓層**：在建築模型上查看每台攝影機的狀態，並連結到裝置。
- **裝置管理**：新增、編輯、刪除攝影機。每台可設定自己的 RTSP 網址，沒填的沿用共用來源。
- **MCP 與 Agent**：外部工具或 ADK Agent 可用自然語言查詢與管理攝影機。

## 啟動

需要 Docker Desktop。在 repo 根目錄執行：

```powershell
docker compose up --build -d
```

| 服務 | 網址 |
| :-- | :-- |
| 操作介面 | http://localhost:3000 |
| API 說明 | http://localhost:8000/docs |
| MCP | http://localhost:8000/mcp/ |

系統沒有登入功能，所有服務只接受本機連線，資料庫不對外開放。

### 看到第一個畫面

首次啟動全新的資料庫時會建立範例裝置，但在設定影像來源之前會顯示「連不上攝影機」。

1. 開啟 http://localhost:3000/devices ，編輯範例裝置或新增攝影機。
2. 在「RTSP 網址」填入攝影機的網址，例如 `rtsp://帳號:密碼@192.168.1.10:554/stream1`。實際路徑請查攝影機的說明書。
3. 狀態選「啟用」並儲存，再到監看牆查看。

影像由這台電腦上的程式提供時，主機名稱要寫 `host.docker.internal`，不能寫 `localhost`，因為後端在容器內執行。

## 設定

複製 `.env.example` 為 `.env` 後修改，再執行一次啟動指令即可生效。

| 變數 | 用途 | 預設值 |
| :-- | :-- | :-- |
| `CAMERA_RTSP_URL` | 沒填 RTSP 網址的攝影機共用的來源；設為空字串代表不使用 | `rtsp://host.docker.internal:554/live` |
| `POSTGRES_USER`、`POSTGRES_PASSWORD` | 資料庫帳密，只在建立全新資料庫時寫入 | `postgres` |
| `ALLOWED_HOSTS` | 除了 `localhost` 與 IP 位址以外，允許用來連線的主機名稱，以逗號分隔 | 無 |
| `GOOGLE_API_KEY` | ADK Agent 使用的 Gemini 金鑰 | 無 |

其他後端設定（偵測頻率、偵測執行緒數、模型網址等）列在 [backend/app/config.py](backend/app/config.py)，可在 `docker-compose.yml` 的 `backend` 以環境變數覆寫。

RTSP 網址可以包含帳密。密碼會存進資料庫，但在介面、API、MCP 與日誌中一律顯示為 `***`。

## ADK Agent

用自然語言查詢、建立與刪除攝影機。先在 `.env` 填入 `GOOGLE_API_KEY`，再擇一啟動。

以 Docker 執行：

```powershell
docker compose --profile agent up --build -d
```

或在本機執行，需要 Python 3.11 或 3.12。指令都在 repo 根目錄輸入：

```powershell
python -m venv camera_agent/.venv
camera_agent\.venv\Scripts\python -m pip install -r camera_agent/requirements.txt
camera_agent\.venv\Scripts\adk web --port 8501 camera_agent
```

兩種方式都開啟 http://localhost:8501。

## MCP

MCP 用戶端請連 `http://localhost:8000/mcp/`，結尾的斜線不可省略。`.gemini/settings.json` 已為 Gemini CLI 設定好。另有 `/api/mcp` 供只會送單次 JSON-RPC 請求的舊用戶端使用。

工具有 `list_camera_status`、`get_camera_info`、`create_camera`、`delete_camera`、`get_face_detection_summary`。

## 架構

```
瀏覽器 ── nginx :3000 ──(同源 /api)── backend :8000 ── PostgreSQL
                                        ├ api/                 REST 路由
Agent ────────────(/mcp/)───────────────┤ mcp_app.py           MCP 工具
                                        ├ services/devices.py  裝置的商業邏輯，REST 與 MCP 共用
                                        └ streaming/           擷取、偵測、編碼
```

- 同一個 RTSP 網址只連線一次，由所有使用它的攝影機共用；每個影格只編碼一次，由所有觀看者共用。
- 人臉偵測在獨立執行緒執行，出錯或變慢都不影響影像。
- 監看牆以每秒一張的縮圖更新，只有放大的那台使用 MJPEG。瀏覽器對同一網站最多開 6 條連線，多格 MJPEG 會讓整個介面卡住。
- 影格與偵測狀態存在記憶體，因此後端只能以單一程序執行；重啟後人臉偵測會回到關閉。

| 路徑 | 內容 |
| :-- | :-- |
| `backend/app/` | API、MCP、串流與資料庫遷移 |
| `frontend/src/` | 操作介面；攝影機功能在 `features/cameras/`，3D 樓層在 `features/building/`，共用元件在 `components/` |
| `camera_agent/` | ADK Agent |
| `tools/ifc/` | 3D 模型的 IFC 原始檔與轉檔工具 |
| `e2e/`、`scripts/` | 測試用 RTSP 伺服器與整合檢查 |
| `docs/week13/` | 3D 檢視器的原始課程作業文件，只供參考 |

## 效能

backend 程序的 CPU 用量（100% 代表用滿 1 個核心）。以記憶體產生 1280×720、30 fps 的影像，不含 RTSP 解碼：

| 觀看者 | 人臉偵測 | 重構前 CPU | 重構後 CPU | 重構前 fps | 重構後 fps |
| :-- | :-- | --: | --: | --: | --: |
| 0 | 關 | 4% | 2% | – | – |
| 1 | 關 | 17% | 12% | 24.8 | 30.0 |
| 4 | 關 | 67% | 15% | 約 24 | 30.0 |
| 8 | 關 | 128% | 20% | 約 24 | 30.0 |
| 1 | 開 | 303% | 93% | 20.2 | 30.0 |

每台攝影機使用自己的 RTSP 網址時，會多出解碼成本（1280×720、30 fps 的 H.264）：

| 攝影機 | CPU | 最慢一路 |
| --: | --: | --: |
| 1 | 16% | 30.0 fps |
| 8 | 162% | 30.0 fps |
| 15 | 370% | 29.9 fps |

以上在同一台 12 核電腦的 Docker Desktop 量測，重構後的 CPU 取 4 次量測的典型值；8 位觀看者介於 18–21%，開啟偵測介於 88–96%。電腦同時執行其他工作時會更高。RTSP 影像來自測試伺服器，尚未以真實攝影機驗證。

## 維護

### 更新版本

先[備份](#備份與還原)，再執行：

```powershell
git pull
docker compose up --build -d
```

裝置資料會保留，資料庫結構在啟動時自動升級。

從重構前的版本更新時，`git pull` 會刪除當時一併納入版控的 `node_modules` 與 `.venv`。以 Docker 執行不受影響；要在本機開發前端時，請重新執行 `npm --prefix frontend ci`。

### 備份與還原

備份到 `backups/`，這個資料夾不會進入 git：

```powershell
New-Item -ItemType Directory -Force backups
docker compose exec db pg_dump -U postgres -d building_monitor -Fc -f /tmp/backup.dump
docker compose cp db:/tmp/backup.dump backups/backup.dump
```

還原會**刪除目前的資料庫**，再以備份內容重建。舊版的備份也適用，結構會在後端啟動時升級：

```powershell
docker compose stop backend
docker compose cp backups/backup.dump db:/tmp/backup.dump
docker compose exec db dropdb -U postgres building_monitor
docker compose exec db createdb -U postgres building_monitor
docker compose exec db pg_restore -U postgres -d building_monitor /tmp/backup.dump
docker compose start backend
```

備份檔含有 RTSP 密碼，請妥善保管，也不要放在 `backups/` 以外的專案資料夾。`docker compose down -v` 會刪除所有資料。

### 更改既有資料庫的密碼

只改 `.env` 不會更改既有資料庫的密碼，後端會因此連不上。請先在資料庫內修改，並依提示輸入新密碼：

```powershell
docker compose exec db psql -U postgres -d building_monitor -c "\password"
```

接著把 `.env` 的 `POSTGRES_PASSWORD` 改成相同的值，再套用：

```powershell
docker compose up -d
```

### 離線環境的人臉模型

第一次開啟人臉偵測時會下載模型，之後保存在 volume。無法連網時，請在其他電腦下載 [yolov8n-face.pt](https://github.com/YapaLab/yolo-face/releases/download/1.0.0/yolov8n-face.pt)，再放進容器：

```powershell
docker compose cp yolov8n-face.pt backend:/app/models/yolov8n-face.pt
```

檔案會驗證 SHA-256，不符時不會載入，並在介面顯示原因。

### 開放給區域網路

系統沒有登入功能，開放後同網段的任何人都能觀看影像、修改與刪除裝置。確定要開放時，把 `docker-compose.yml` 中 `frontend` 的 `"127.0.0.1:3000:80"` 改成 `"3000:80"`，再執行一次啟動指令。其他服務的 port 不需要更改。

其他裝置以 IP 位址連線即可，例如 `http://192.168.1.20:3000`。要用電腦名稱連線時，把名稱填入 `.env` 的 `ALLOWED_HOSTS`，否則後端會回 421。這項檢查與來源檢查一起防止惡意網頁透過你的瀏覽器操作系統。

### 更新 3D 模型

見 [tools/ifc/README.md](tools/ifc/README.md)。

## 開發與測試

前端開發伺服器會把 `/api` 轉給本機的後端：

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

後端測試使用獨立的暫存資料庫：

```powershell
docker compose --profile test run --rm --build backend-test pytest -q
```

端對端測試使用獨立的 `surv-e2e` 環境，內含 15 路測試 RTSP 影像，可與正式環境同時執行：

```powershell
docker compose -p surv-e2e -f docker-compose.yml -f docker-compose.e2e.yml --profile agent up --build -d --wait
npm --prefix frontend run test:e2e
```

第一次執行前，請先在 `frontend` 安裝測試用瀏覽器：`npx playwright install chromium`。

| 指令 | 檢查內容 |
| :-- | :-- |
| `python scripts/verify_stack.py` | 串流、關閉流程、存取限制、Agent 連線 |
| `python scripts/verify_repo.py` | 版控內容與測試影像規格 |
| `python scripts/verify_ifc.py` | IFC 轉檔結果 |
| `docker compose --profile test run --rm backend-test python scripts/bench_stream.py` | 串流效能 |

測試環境用完後關閉：

```powershell
docker compose -p surv-e2e -f docker-compose.yml -f docker-compose.e2e.yml --profile agent down
```
