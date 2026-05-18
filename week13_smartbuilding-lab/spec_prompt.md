# Smart Building IFC 3D 檢視器 — Spec Prompt（學生 Lab 作業）

> **使用方式**：將本文件整份貼給 AI 助手（Claude Code / Cursor / Copilot Chat 等）作為作業需求書，AI 應能依照本規格從零完成整個專案。

---

## 1. 作業目標

請你（AI 助手）建立一個 **單頁 Web 應用**，使用 **React + Three.js**，在瀏覽器中以 3D 互動方式呈現一棟智慧建築模型。原始資料是一個 IFC 檔（`smart_building.ifc`，IFC4 schema，由 IfcOpenShell 0.8.5 產生，主題為「Smart Building Camera Demo」）。

最終使用者應能：
- 用滑鼠軌道環繞、縮放、平移檢視整棟建築
- 點擊建築物內部任一台監視攝影機，看到該攝影機的詳細屬性（CameraID、IP、RTSP URL 等）
- 從側邊清單選擇樓層 F1–F15，將視圖隔離到該層（只顯示該樓層的元件）
- 切換牆面顯示模式：**實體 / 半透明 / 線框**，以便透視內部設備

---

## 2. 輸入資料說明

### 2.1 檔案概觀

`smart_building.ifc` 結構：

- 1 個 `IFCBUILDING`（Name = `Main Building`）
- 15 個 `IFCBUILDINGSTOREY`（Name = `F1`, `F2`, …, `F15`），樓層間距 3.5 m
- 每層樓由以下元素組成：
  - 1 個 `IFCSLAB`（樓板，厚 0.2 m，PredefinedType = `.FLOOR.`）
  - 4 面 `IFCWALL`（南/北/東/西外牆，3.3 m 高、0.2 m 厚）
  - 1 個 `IFCAUDIOVISUALAPPLIANCE`（PredefinedType = `.CAMERA.`，1.5 × 1.5 × 0.5 m 方塊，西南角天花板下吊頂安裝。**刻意放大**以便在 50 m 級樓層中視覺/點擊辨識）
- 全部幾何皆為 `IFCEXTRUDEDAREASOLID` over `IFCRECTANGLEPROFILEDEF`，極單純
- 座標單位：**公尺**

**階梯式塔樓造型**：建築物呈金字塔式 setback，每 3 層樓往內縮 5 m（造型設計）：

| 樓層     | 樓板邊長 |
|---------|---------|
| F1–F3   | 50 × 50 m |
| F4–F6   | 45 × 45 m |
| F7–F9   | 40 × 40 m |
| F10–F12 | 35 × 35 m |
| F13–F15 | 30 × 30 m |

牆面隨對應樓板尺寸縮短（厚度固定 0.2 m）；攝影機固定貼著該層內側西南牆 1 m 處的天花板下方。

### 2.2 攝影機屬性（重點）

每台攝影機透過 `IfcRelDefinesByProperties` 連到一組 `IfcPropertySet`，內含這些 `IFCPROPERTYSINGLEVALUE`：

| 屬性 | 型別 | 範例 |
|---|---|---|
| `CameraID` | IFCLABEL | `CAM-F01` |
| `Floor` | IFCINTEGER | `1` |
| `Model` | IFCLABEL | `Generic-IPCam-4MP` |
| `IPAddress` | IFCLABEL | `192.168.10.101` |
| `RTSPUrl` | IFCLABEL | `rtsp://192.168.10.101:554/stream1` |
| `Resolution` | IFCLABEL | `2560x1440` |
| `InstallLocation` | IFCLABEL | `Ceiling-SW-Corner` |

**這些屬性必須完整保留並在 UI 上呈現。**

### 2.3 注意事項

- **F1–F15 的 elevation 並非單調遞增**：F1=0、F2=3.5、F3=7、F4=17.5、F5=14、F6=21、… 因此側邊清單必須依 IFC 內 `IFCLOCALPLACEMENT` 解出的實際 Z 值排序，不能用樓層名稱字串排序。
- 攝影機是被放在樓板上方的小盒子；牆是擋住攝影機的主要遮蔽物 — 這就是「半透明 / 線框」切換功能存在的理由。

---

## 3. 技術選型（強制）

- **建置工具**：Vite
- **框架**：React 18+ with TypeScript
- **3D**：three.js + @react-three/fiber + @react-three/drei
- **狀態管理**：zustand（不要 Redux / Context 過度設計）
- **IFC 處理策略**：**預先轉檔**為 glTF/GLB + JSON 元資料，前端不安裝 web-ifc / ThatOpen Engine。
  - 轉檔工具：IfcOpenShell（Python）+ trimesh
  - 轉檔腳本：本套件已附在 `tools/convert_ifc.py`，直接用即可

理由：本 IFC 檔極小（< 100KB、< 100 個元素），預先轉檔可讓前端零 WASM 依賴、毫秒級載入。

---

## 4. 功能需求

### F1. OrbitControls 軌道相機
- 滑鼠左鍵旋轉、右鍵平移、滾輪縮放
- 啟用 damping
- 初始相機位置應能看到整棟建築

### F2. 點選攝影機 → 屬性面板
- 點擊任一攝影機（紅色方塊）→ 右側浮出屬性面板，顯示該攝影機所有屬性（依 2.2 表格欄位）
- 點擊空白處或非攝影機 → 面板關閉
- RTSP URL 用 monospace 字體
- 同時被選中的攝影機要有視覺強調（emissive 高亮 / outline）

### F3. 樓層側邊清單 + 隔離 / 聚焦
- 左側固定欄位列出 F15→F1（依 elevation 由上而下，即天花板層在上）
- 點擊樓層 → 只顯示該樓層的所有元件（樓板 + 4 牆 + 1 攝影機）
- 再次點擊同一樓層 → 取消隔離（顯示全部）
- 額外提供「全部顯示」按鈕

### F4. 牆面顯示模式切換
- 右下角浮動三選一控制：
  - **Solid**：不透明（預設）
  - **Translucent**：opacity 0.25、`depthWrite=false`，可透視看到內部攝影機
  - **Wireframe**：線框
- 只影響 **牆面**；樓板與攝影機不受影響

---

## 5. 資料流規格

### 5.1 轉檔腳本輸出

`tools/convert_ifc.py` 必須產生兩個檔案到 `public/`：

#### `public/smart_building.glb`
- 所有 IFC 幾何體（slab + wall + camera）合併為一個 glTF binary
- **每個 mesh 的 node name 必須是其 IFC `GlobalId`**（前端用此值對應元資料）
- 使用世界座標（`USE_WORLD_COORDS=True`）

#### `public/metadata.json`

```json
{
  "cameras": [
    {
      "globalId": "095FJni_zE1Ar5AiwSwkfe",
      "name": "CAM-F01",
      "floor": "F1",
      "cameraId": "CAM-F01",
      "model": "Generic-IPCam-4MP",
      "ipAddress": "192.168.10.101",
      "rtspUrl": "rtsp://192.168.10.101:554/stream1",
      "resolution": "2560x1440",
      "installLocation": "Ceiling-SW-Corner"
    }
  ],
  "storeys": [
    {
      "globalId": "...",
      "name": "F1",
      "elevation": 0.0,
      "elementIds": ["<slab globalId>", "<wall globalId>", "..."]
    }
  ],
  "elementToFloor": {
    "<elementGlobalId>": "F1"
  },
  "elementKind": {
    "<elementGlobalId>": "wall"
  }
}
```

`elementKind` 值僅可為：`"wall"` / `"slab"` / `"camera"`。
`elementToFloor` 與 `elementKind` 從 `IfcRelContainedInSpatialStructure` 反查產生。

---

## 6. 期待的目錄結構

```
smartbuilding/
├── smart_building.ifc                  # 原始檔（請勿修改）
├── tools/                              # 已附在交付包，直接用
│   ├── convert_ifc.py                  # IFC → GLB + metadata.json
│   └── requirements.txt                # ifcopenshell, trimesh, numpy
├── public/
│   ├── smart_building.glb              # 轉檔產出
│   └── metadata.json                   # 轉檔產出
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── index.css
│   ├── types.ts                        # CameraMeta / StoreyMeta / Metadata
│   ├── store/
│   │   └── viewStore.ts                # zustand store
│   └── components/
│       ├── BuildingViewer.tsx          # <Canvas> + 燈光 + OrbitControls
│       ├── BuildingModel.tsx           # useGLTF + raycast 點選 + 視覺化邏輯
│       ├── FloorSidebar.tsx            # F1–F15 清單
│       ├── PropertyPanel.tsx           # 攝影機屬性面板
│       └── ViewControls.tsx            # 牆面模式切換
├── index.html
├── package.json
├── tsconfig.json
└── vite.config.ts
```

### 狀態管理（`viewStore.ts`）

```ts
type WallMode = 'solid' | 'translucent' | 'wireframe';

interface ViewState {
  selectedGlobalId: string | null;
  isolatedFloor: string | null;   // null = 顯示全部
  wallMode: WallMode;
  // setters...
}
```

---

## 7. 驗證項目（Acceptance Criteria）

執行 `npm run dev` 後逐項勾選：

- [ ] 3D 視圖載入成功，可看到 15 層建築堆疊（總高約 49 m）
- [ ] OrbitControls 旋轉 / 縮放 / 平移皆正常
- [ ] 點 F1–F15 任一樓層 → 只剩該層元件顯示；再點同一層 → 回到顯示全部
- [ ] 「全部顯示」按鈕能還原視圖
- [ ] 切換 Translucent → 牆面變半透明，可透視看到內部紅色攝影機
- [ ] 切換 Wireframe → 牆面變線框
- [ ] 點任一攝影機 → 右側面板顯示該攝影機的 CameraID、Floor、Model、IPAddress、RTSPUrl、Resolution、InstallLocation
- [ ] 點空白處或牆 / 樓板 → 屬性面板自動關閉
- [ ] 被選中的攝影機在 3D 視圖中有視覺強調
- [ ] Console 無錯誤、無 React warning

---

## 8. 常見坑（先看再寫，避免重做）

1. **IFC 是 Z-up，glTF / three.js 是 Y-up（很容易忽略）**：trimesh `Scene.export('glb')` **不會**自動把 IFC 的 Z-up 座標轉成 glTF 規範的 Y-up，匯出的 GLB 根節點 matrix 是 identity。直接在 three.js 載入後，建築會「橫躺」— 因為 IFC 的 +Z（高度）被當成 three.js 的 +Z（深度）。由於這個模型 50×50×49.5 m 三邊相近，乍看像方塊不易察覺。修正方式擇一：
   - 前端：包一層 `<group rotation={[-Math.PI / 2, 0, 0]}>`（推薦，能讓學生看見 transform 概念）
   - Python：在 `scene.export()` 之前套用 `scene.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2, [1,0,0]))`
2. **GlobalId 必須保留**：trimesh export GLB 時若沒有正確設定 `node_name`，glTF 內節點會被自動命名為 `geometry_0` / `geometry_1`。請在 `Scene.add_geometry()` 時明確傳入 `node_name=element.GlobalId`，並在轉檔後用 `gltf-pipeline` 或 `node -e "require('gltf-validator')..."` 檢查節點名稱。
2. **共享 Material 副作用**：useGLTF 載入後，若多個 mesh 共用同一個 Material 實例，修改某面牆的 opacity 會牽連到所有牆 / 樓板。在掛載時對需要動態樣式的 mesh 執行 `mesh.material = mesh.material.clone()`。
3. **樓層 Z 軸非單調**：絕對不要用 `'F1' < 'F2'` 字串排序樓層；務必用 metadata.storeys[i].elevation 數值排序。同時注意 `'F10'` 字串會排在 `'F2'` 前面。
4. **SSR 禁區**：three.js 依賴 `window` 與 WebGL，**不要把 `<Canvas>` 放在 SSR 環境執行**（用 Vite 純 CSR 就沒這問題）。
5. **點選命中失敗**：raycast 預設只命中可見且 `raycast` 函式存在的物件。如果做了 `mesh.visible = false` 達成隔離，被隱藏的物件自然不會被命中，這是預期行為。
6. **載入順序**：metadata.json 與 GLB 應在 React 渲染 3D 視圖**之前**全部就緒。建議在 `App.tsx` 用 Suspense + fetch wrapper 確保資料先到。

---

## 9. 啟動指令

```bash
# 1) 轉檔（一次性，產生 public/smart_building.glb 與 public/metadata.json）
python -m venv .venv && source .venv/bin/activate
pip install -r tools/requirements.txt
python tools/convert_ifc.py

# 2) 安裝前端套件
npm install

# 3) 啟動前端開發伺服器
npm run dev
# → 開啟 http://localhost:5173

# 4)（可選）啟動 FastAPI 後端，看「動態 API」拿法 — 見第 10 節
.venv/bin/python -m uvicorn server:app --reload --port 8000 --app-dir bonus
```

---

## 10. 進階任務：靜態檔 vs 動態 API（選做加分）

> 基本需求做完才看這節。`bonus/server.py` 提供完整 FastAPI 參考實作，可直接拿來用、也可自己重寫。

把 `metadata.json` 從靜態檔改成 FastAPI 後端動態提供，讓使用者能即時切換「靜態 vs API」兩種拿法 —— 看見**同一份 metadata，可以有兩種來源。**

### 架構

```
┌──────────────────┐    GET /metadata.json     ┌────────────────────┐
│                  │ ────────────────────────▶ │  Vite (5173)       │
│  Browser         │                           │  靜態檔 = public/  │
│                  │                           └────────────────────┘
│                  │
│                  │    GET /api/metadata      ┌────────────────────┐
│                  │ ────────────────────────▶ │  Vite proxy        │
│                  │                           │  → FastAPI (8000)  │
└──────────────────┘                           │  on-demand parse   │
                                               │  + mtime cache     │
                                               └────────────────────┘
```

### 後端要點（`bonus/server.py`）

- 端點：
  - `GET /api/metadata` — 完整 metadata（同 schema）
  - `GET /api/cameras` — 只回攝影機清單（輕量）
  - `GET /api/cameras/{globalId}` — 單台攝影機
  - `GET /api/health` — 探活 + cache 狀態
- **快取策略**：用 `IFC.stat().st_mtime` 作 key，IFC 沒改就回 in-memory cache，避免每次 request 都重 parse。
- **CORS**：只允許 `http://localhost:5173`（Vite dev origin）。
- **重用既有程式**：直接 `from convert_ifc import build_metadata`；為此 `build_metadata` 已經重構成「不依賴 geometry pass」（透過 `collect_element_kinds()` 從 IFC 關聯反查 kind）。

### 前端要點

- `vite.config.ts` 加 proxy：`/api → http://localhost:8000`，避開 CORS / dev 與 prod 行為一致。
- `src/hooks/useMetadata.ts` 接收 `source: 'static' | 'api'`，切換時自動 re-fetch 並記錄毫秒數。
- 右上角有 source 切換器與耗時顯示；console 也會 log `[metadata] source=... url=... took=...`。

### 啟動順序

```bash
# Terminal 1 — 後端
.venv/bin/python -m uvicorn server:app --reload --port 8000 --app-dir bonus

# Terminal 2 — 前端
npm run dev
```

開 http://localhost:5173，切換右上角「來源」就能對照兩種拿法。

### 教學重點

- 靜態 JSON 部署簡單、HTTP 200 立刻拿到、永遠等同 build 時的快照。
- 動態 API 適合：IFC 由使用者上傳、屬性會變動（攝影機 live 狀態）、要按權限/查詢過濾。
- 兩種方式只是 **資料來源層** 的差別，前端的型別、Component、互動邏輯都不必改 — 這就是為什麼一開始就把 `metadata` 抽成 props 傳遞的價值。

---

## 11. 延伸題（選做，加分）

完成基本需求後，可挑戰以下任一項：

1. **改用 web-ifc 即時解析**：移除 Python 轉檔步驟，改在前端用 `web-ifc` / `@thatopen/components` 直接讀 `smart_building.ifc`，比較載入時間與 bundle 大小差異。
2. **RTSP 模擬預覽**：點攝影機時，在屬性面板嵌入一個假的 video 預覽框（用 placeholder 影像或開源 RTSP-to-HLS gateway 串流）。
3. **剖面工具**：加入水平剖面平面（clipping plane），用滑桿控制高度，可看建築物的橫切面。
4. **選取輪廓**：用 drei 的 `<Outlines />` 或 postprocessing 的 `OutlinePass` 強化選中物件的視覺。
5. **攝影機視錐**：在每台攝影機前方畫出視野視錐（用 `THREE.CameraHelper` 或自製 cone），表現它的監視範圍。
6. **匯出 / 分享狀態**：把目前的相機角度、隔離樓層、選中攝影機編碼成 URL hash，重新整理或分享連結後可還原。

---

## 11. 繳交檢核

- 提交時請確保以下檔案全部存在且可運作：
  - `tools/convert_ifc.py`、`tools/requirements.txt`
  - `public/smart_building.glb`、`public/metadata.json`
  - 完整的 `src/` 程式碼
  - `package.json` 含正確依賴
- 在 README 或 commit 訊息中說明：實作思路、遇到的坑、選做的延伸題（若有）。

祝寫得開心。如果卡住，先回頭重讀第 8 節「常見坑」。
