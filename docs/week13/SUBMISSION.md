# 繳交規範與評分

## 繳交內容

把整份專案壓縮成 zip 或推上 git repo，**必須包含**：

1. **所有原始碼**（`src/`、`index.html`、`package.json`、`vite.config.ts`、`tsconfig.json`）
2. **`smart_building.ifc`**（原檔，未修改）
3. **`public/smart_building.glb`** 與 **`public/metadata.json`**（轉檔產出）
4. **`tools/convert_ifc.py`**（直接用拿到的版本即可）
5. **`README.md`** —— 包含：
   - 啟動指令（`npm install && npm run dev`）
   - 你的實作筆記（亮點、遇到的坑、用了哪個 AI 工具）
   - 若做了 bonus，說明怎麼啟動後端
6. **Git history**（最少 5 個 commit，能看出你的迭代過程）
7. **`prompts.md`**（可選但加分）—— 你下給 AI 的關鍵 prompt 摘錄

**不要繳交** `node_modules/`、`.venv/`、`dist/`。

---

## 驗收清單（總分 100）

### 基礎功能 — 60 分

| 項目 | 分數 | 驗收方式 |
|---|---|---|
| 環境可一鍵啟動 | 5 | `npm install && npm run dev` 無錯誤跑起 |
| 3D 場景顯示 15 層建築階梯造型 | 10 | 對照 `assets/reference-overview.png` |
| OrbitControls 旋轉/縮放/平移 | 5 | 滑鼠操作正常，啟用 damping |
| 樓層側邊清單依 elevation 由上而下排 | 5 | F15 在最上、F1 在最下；非字串排序 |
| 點樓層 → 隔離；再點 → 取消 | 8 | 點 F5 只剩 F5，再點 F5 恢復全部 |
| 「全部顯示」按鈕運作 | 2 | 從隔離態點按鈕回到全部 |
| 牆面三段切換（實體/半透明/線框） | 8 | 半透明能看見內部攝影機 |
| 點攝影機 → 屬性面板顯示完整欄位 | 12 | CameraID/Floor/Model/IP/RTSP/Resolution/InstallLocation 全有 |
| 被選中攝影機有視覺強調 | 3 | emissive / outline 任一即可 |
| 點空白處或非攝影機 → 面板關閉 | 2 | onPointerMissed 行為正常 |

### 程式品質 — 20 分

| 項目 | 分數 | 驗收方式 |
|---|---|---|
| TypeScript 無 error/warning | 5 | `tsc -b --noEmit` 乾淨 |
| Console 無錯誤（favicon 404 例外） | 3 | 開 DevTools 確認 |
| 元件職責清晰（不是全塞 App.tsx） | 5 | 至少拆出 BuildingModel / FloorSidebar / PropertyPanel / ViewControls |
| 狀態管理合理（用 zustand 或 context） | 4 | 不要 prop drilling 3 層以上 |
| README 寫得清楚 | 3 | 啟動指令 + 實作筆記 |

### Agentic 開發過程 — 10 分

| 項目 | 分數 | 驗收方式 |
|---|---|---|
| Git history 顯示迭代過程 | 5 | 至少 5 個有意義的 commit |
| 在 README 或 prompts.md 反思 AI 協作 | 5 | 哪些 prompt 有效、哪些 AI 犯過什麼錯、你怎麼修正 |

### 進階加分 — 10 分

| 項目 | 分數 | 驗收方式 |
|---|---|---|
| 動態 API（bonus） | 6 | 右上角可切換 Static/API，兩者都能拿到 metadata |
| UI 細節打磨 | 2 | 例如：載入動畫、hover 提示、tabular numbers |
| 自選擴充 | 2 | spec §11 的延伸題擇一（剖面、視錐、URL state 等） |

**總分 100**。基礎功能拿滿 60 即過關。

---

## 共同提示

- **能跑** > **漂亮** > **完整功能**。先確保任何時刻 `npm run dev` 都能起、視覺有東西。
- 若 bonus 動態 API 沒做完不要硬塞進去害基礎功能跑不起 —— **可以動的 60 分** 勝過 **動不了的 80 分**。
- 用 git branch 試新東西，主幹永遠保持可跑。

---

## 防偷懶聲明

歡迎用 AI 協助開發，但請務必：

1. **你自己跑過、驗證過** —— 老師會現場 demo，叫不出來的功能不算分。
2. **保留 prompt 痕跡** —— 加分項目之一就是看你的 prompt 怎麼寫。
3. **不准直接從別組 fork** —— GitHub 公開的智慧建築範例專案也禁止照抄。

祝寫得開心。
