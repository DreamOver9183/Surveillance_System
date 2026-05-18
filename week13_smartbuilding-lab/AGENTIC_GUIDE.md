# Agentic Engineering 工作流指南

> 本作業要求你用 **AI 助手**（Gemini CLI、GitHub Copilot、Antigravity、Cursor 等）作為主要開發者，你的角色是 **指揮 + 驗收 + 除錯**，而不是手寫每一行 code。

---

## 核心原則

1. **規格先行**：每次開新對話，先把 `spec_prompt.md` 整份貼給 AI，建立共同 context。後續每個 prompt 都可以引用「依 spec §F2」這種寫法。
2. **小步快跑**：別一次叫 AI 寫整個專案。**一個檔案、一個功能、一次驗證**。AI 一次寫太多很容易出錯且難以除錯。
3. **看清楚再貼上**：AI 經常引用過時的 API 版本（特別是 `web-ifc` / `three.js` / `@react-three/fiber` 跨大版本之間），執行前先讀懂它寫了什麼。
4. **失敗了告訴它細節**：錯誤訊息整段貼回去，不要只說「跑不起來」。AI 看到完整 stack trace 才能定位。
5. **Commit 是分段點**：每完成一個能跑的功能就 `git commit`。下次 AI 寫壞了你能 `git diff` 看出差別。

---

## 工具特性速覽

| 工具 | 優勢 | 限制 / 注意 |
|---|---|---|
| **Gemini CLI** | 大 context 視窗，可一次塞整份 spec + 多個檔案；支援多輪 | 對 React/Three.js 細節要驗證 |
| **GitHub Copilot Chat (VS Code)** | 邊寫邊問，會自動引用打開的檔案 | spec 放在 workspace 內讓它索引 |
| **Antigravity (Google)** | Agent 模式可以連續執行多步驟（建檔/裝套件/跑 dev server） | 看清楚它在做什麼，必要時打斷 |
| **Cursor / Claude Code** | Apply patch 流暢、適合改既有檔案 | 注意 model 選擇 (Claude / GPT-4 / Gemini) |

**選一個你最熟的工具就好**，不必比較。重點是練好「跟 AI 協作」的肌肉。

---

## 推薦的 Day-by-Day Prompt

### Day 1 — 環境與骨架

**Prompt 1（先貼 spec 再貼這段）：**

```
依 spec_prompt.md，請幫我在這個目錄建立 Vite + React + TypeScript 專案骨架。
- 安裝 three、@react-three/fiber、@react-three/drei、zustand
- 建立 src/main.tsx、src/App.tsx、index.html、vite.config.ts、tsconfig.json
- App.tsx 只要先放一個 <Canvas> 顯示空場景 + OrbitControls + 環境光 + 一顆參考用的 box
- 不要急著載 GLB，先確保 npm run dev 能跑、Canvas 能顯示

完成後告訴我下一步該執行什麼。
```

驗收：`npm run dev`，瀏覽器看得到一個可拖曳的場景。Commit。

**Prompt 2：**

```
請幫我跑 tools/convert_ifc.py 產生 public/smart_building.glb 與 public/metadata.json。
這個腳本已經寫好，你直接幫我建 venv 安裝依賴然後執行就好。執行完讓我看輸出。
```

驗收：`public/` 多出兩個檔案。Commit。

### Day 2 — 載入模型 + 樓層 + 牆面

**Prompt 3：**

```
spec_prompt.md §4 與 §F3、§F4 是這次任務。

需求：
1. App.tsx 用 fetch('/metadata.json') 先把 metadata 載入，再渲染 Canvas（用 Suspense）
2. 新增 src/components/BuildingModel.tsx，useGLTF 載 /smart_building.glb
3. 注意 spec §8 第 1 條的 Z-up vs Y-up 坑，記得旋轉
4. 新增 src/store/viewStore.ts（zustand）管 isolatedFloor 與 wallMode
5. 新增 src/components/FloorSidebar.tsx（按 elevation 由上而下排，不是字串排序）
6. 新增 src/components/ViewControls.tsx 牆面三段切換

完成後我會驗證：點 F5 應該只剩 F5 顯示；切換半透明牆面應該變透明。
```

驗收：對照 `assets/reference-overview.png` 與 spec §7 前 5 項。Commit。

### Day 3 — 攝影機點選 + 屬性面板 + 打磨

**Prompt 4：**

```
spec §F2：點擊攝影機 → 屬性面板。

1. BuildingModel 加 onPointerDown handler，從 e.intersections 找 kind === 'camera' 的物件，
   取出 globalId 寫進 store
2. 點到空白處（onPointerMissed）清除選取
3. 被選中的攝影機要視覺強調（emissive 加亮）
4. 新增 src/components/PropertyPanel.tsx，從 store 讀 selectedGlobalId，
   去 metadata.cameras 找對應屬性，顯示 CameraID/Floor/Model/IP/RTSP/Resolution/InstallLocation
5. RTSP URL 用 monospace 字體

確認完成後幫我把整個 src/index.css 整理乾淨，深色主題、左側欄/中央 Canvas/右側面板的三欄 grid 布局。
```

驗收：對照 `assets/reference-translucent.png`。Commit。

**Prompt 5（打磨）：**

```
最後檢查：對照 spec §7 驗證清單逐項確認，把缺的補上。
跑 tsc -b --noEmit 確認沒 type error，跑 npm run dev 開瀏覽器手動驗證。
最後幫我寫一份簡短 README 給老師看（如何啟動、有什麼亮點）。
```

### Day 4（選做）— 動態 API

見 `bonus/BONUS.md`。

---

## 常見坑（AI 容易踩，請你預先警告它）

1. **`web-ifc` vs 預先轉檔**：本作業要求**預先轉檔**（已附 `tools/convert_ifc.py`），不要讓 AI 推你去用 `web-ifc` 即時解析 — 那是另一條路線。
2. **R3F 版本相依**：`@react-three/fiber` 8.x 和 9.x API 略有差，AI 容易混。先 lock version 比較安全。
3. **trimesh 的 Z-up 坑**：見 spec §8 第 1 條。如果你的建築橫躺、或浮在空中，就是這個。
4. **樓層字串排序 ≠ 數字排序**：`'F10' < 'F2'` 在字串比較下成立，會把樓層順序搞亂。一定要按 elevation 數值。
5. **Material 共享**：useGLTF 載入後多個 mesh 可能共用同個 material，修改 opacity 會牽連全部。先 `mesh.material = mesh.material.clone()`。
6. **三個 server 同時跑記得清 port**：dev server 沒關乾淨 → port 被佔 → 下次 `npm run dev` 跑到別的 port，瀏覽器拿不到 GLB。

---

## 你需要練的判讀力

當 AI 回給你一段 code，問自己：

- 它 import 的套件版本對嗎？
- 它假設的檔案路徑（public/, src/）跟你的專案結構一致嗎？
- 它修改了哪些既有檔案？沒列出來的會被覆蓋嗎？
- 它建議的指令真的能在你 OS 上跑嗎？（macOS / Windows / WSL 差異）

不要急著按 Apply。**讀 → 想 → 跑 → 驗證**。
