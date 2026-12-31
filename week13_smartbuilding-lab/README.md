# IFC 轉檔工具

把 `smart_building.ifc` 轉成主前端「3D 樓層」頁使用的模型與資料。

原本獨立的 3D 檢視器已併入主前端（`frontend/src/features/building/`）。要查看原始版本，請取出 git tag `pre-refactor`。

## 重新轉檔

需要 Python 3.11。在本資料夾執行：

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r tools/requirements.txt
python tools/convert_ifc.py
```

預設會更新 `frontend/public/building/` 的兩個檔案。加上 `--out-dir <資料夾>` 可輸出到其他位置。

| 檔案 | 內容 |
| :-- | :-- |
| `smart_building.glb` | 所有幾何，每個網格節點以 IFC GlobalId 命名 |
| `metadata.json` | 攝影機屬性、樓層清單、構件與樓層的對應 |

轉檔後要重建前端才會生效。裝置以 GlobalId 對應 3D 攝影機，因此修改 IFC 時請保留原有攝影機的 GlobalId，否則裝置表單會顯示「對應已失效」。

## 驗證

在 repo 根目錄執行 `python scripts/verify_ifc.py`，會在乾淨的容器內重新轉檔，並與版控中的檔案比對。需要 Docker 與網路。

## 其他內容

- `bonus/`：以 FastAPI 從 IFC 即時提供 metadata 的範例，主系統沒有使用。
- `spec_prompt.md`、`AGENTIC_GUIDE.md`、`SUBMISSION.md`、`bonus/BONUS.md`：原課程作業文件，其中的路徑與指令描述的是併入前的專案。
