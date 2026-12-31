# Bonus：動態 metadata API

> 基礎功能跑完才進來。價值 6 分（見 `SUBMISSION.md`）。

---

## 目標

把 `metadata.json` 從**靜態檔**改成**動態 API**，讓使用者在 UI 上可以即時切換兩種來源 ——
看見「同一份 metadata、兩種拿法」。

```
┌──────────┐  /metadata.json (static)   ┌────────────┐
│          │ ───────────────────────────▶│ Vite       │
│ Browser  │                             │  public/   │
│          │  /api/metadata  (dynamic)   ├────────────┤
│          │ ───────────────────────────▶│ Vite proxy │──▶ FastAPI (:8000)
└──────────┘                             └────────────┘
```

---

## 你要做的事

1. **使用本目錄的 `server.py`** 啟動 FastAPI 後端（已寫好參考實作；你也可以自己重寫）。
2. **在 `vite.config.ts` 加 proxy**：

   ```ts
   server: {
     proxy: { '/api': 'http://localhost:8000' },
   }
   ```

3. **抽出 fetch 邏輯**：建一個 hook `useMetadata(source)`，吃參數 `'static' | 'api'`，內部依參數選 URL：
   - static → `/metadata.json`
   - api → `/api/metadata`
   - 量測載入時間，console.log 出來

4. **UI 加 source 切換器**：右上角放兩個 button（靜態 JSON / API），顯示載入毫秒數。

5. **驗收**：兩種來源回的 metadata 都能正常驅動所有原本的功能（樓層、屬性面板皆能用）。

---

## 啟動

```bash
# Terminal 1 — 後端（先安裝：pip install -r tools/requirements.txt）
.venv/bin/python -m uvicorn server:app --reload --port 8000 --app-dir bonus

# Terminal 2 — 前端
npm run dev
```

打開 http://localhost:5173 ，切換右上角來源即可。

---

## `server.py` 重點導讀

請先讀 `server.py` 再用，重點：

1. **重用 `tools/convert_ifc.py` 的 `build_metadata()`** —— 不重新發明輪子，靜態與動態回的 JSON 完全一致。
2. **mtime cache**：用 `IFC.stat().st_mtime` 作 key，IFC 沒改就回 in-memory cache。第一次 request 才會 parse IFC。
3. **CORS** 設定只允許 `http://localhost:5173`。
4. 額外有 `GET /api/cameras` 與 `GET /api/cameras/{globalId}` 兩個端點 —— 不必用到，但是個現實 API 的好示範（精細化端點 vs 全量端點）。

---

## 教學重點

這題真正要看見的是：

- **靜態 JSON**：build time 快照、永遠相同；deploy 簡單；缺點是 IFC 變動時要重新轉檔。
- **動態 API**：on-demand parse；可加權限、過濾、live 屬性；缺點是要多一個 server 程序。
- **前端 component / type / 互動邏輯完全不用改** —— 因為兩個端點 schema 一致。這是把 data layer 與 view layer 解耦的好處。

寫完後請在 README 簡短說明：你比較喜歡哪種、為什麼。
