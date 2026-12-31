"""FastAPI server that serves the building's metadata dynamically from the IFC.

Endpoints:
    GET /api/metadata               — full metadata (cameras + storeys + maps)
    GET /api/cameras                — list of cameras only
    GET /api/cameras/{global_id}    — single camera by IFC GlobalId
    GET /api/health                 — quick liveness probe + cache state

Run (from docs/week13; needs tools/ifc/requirements.txt):
    python -m uvicorn server:app --reload --port 8001 --app-dir bonus
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

import ifcopenshell
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# Re-use the IFC→metadata logic that lives in tools/ifc/convert_ifc.py
IFC_TOOL = Path(__file__).resolve().parents[3] / "tools" / "ifc"
sys.path.insert(0, str(IFC_TOOL))
from convert_ifc import build_metadata  # noqa: E402

IFC_PATH = IFC_TOOL / "smart_building.ifc"

app = FastAPI(title="Smart Building Metadata API", version="0.1.0")

# Vite dev server lives at 5173; allow it during local dev.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

_cache: dict[str, Any] = {"mtime": None, "data": None, "parsed_ms": 0.0}


def _get_metadata() -> dict:
    """Parse IFC on first call and whenever the file mtime changes."""
    if not IFC_PATH.exists():
        raise HTTPException(status_code=500, detail=f"IFC not found: {IFC_PATH}")
    mtime = IFC_PATH.stat().st_mtime
    if _cache["mtime"] != mtime or _cache["data"] is None:
        start = time.perf_counter()
        model = ifcopenshell.open(str(IFC_PATH))
        _cache["data"] = build_metadata(model)
        _cache["parsed_ms"] = (time.perf_counter() - start) * 1000.0
        _cache["mtime"] = mtime
    return _cache["data"]


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "ifc_path": str(IFC_PATH.relative_to(ROOT)),
        "ifc_mtime": _cache["mtime"],
        "cache_warm": _cache["data"] is not None,
        "last_parse_ms": round(_cache["parsed_ms"], 1),
    }


@app.get("/api/metadata")
def metadata() -> dict:
    return _get_metadata()


@app.get("/api/cameras")
def cameras() -> list[dict]:
    return _get_metadata()["cameras"]


@app.get("/api/cameras/{global_id}")
def camera(global_id: str) -> dict:
    cams = _get_metadata()["cameras"]
    for cam in cams:
        if cam["globalId"] == global_id:
            return cam
    raise HTTPException(status_code=404, detail=f"camera not found: {global_id}")
