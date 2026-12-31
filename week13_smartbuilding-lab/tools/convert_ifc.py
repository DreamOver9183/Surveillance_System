"""Convert smart_building.ifc into a glTF (.glb) plus a metadata.json sidecar.

Output:
- smart_building.glb  — all geometry; each mesh node is named by IFC GlobalId
- metadata.json       — camera attributes, storey list, element→floor mapping

預設輸出到主前端的 frontend/public/building/，供「3D 樓層」頁使用。

Run (from week13_smartbuilding-lab):
    python tools/convert_ifc.py [--out-dir DIR]
"""
from __future__ import annotations

import argparse
import json
import multiprocessing
from pathlib import Path

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element
import numpy as np
import trimesh


ROOT = Path(__file__).resolve().parent.parent
IFC_PATH = ROOT / "smart_building.ifc"
DEFAULT_OUT_DIR = ROOT.parent / "frontend" / "public" / "building"


def kind_from_element(element) -> str | None:
    ifc_type = element.is_a()
    if ifc_type == "IfcWall":
        return "wall"
    if ifc_type == "IfcSlab":
        return "slab"
    if ifc_type == "IfcAudioVisualAppliance":
        return "camera"
    return None


def collect_element_kinds(model: ifcopenshell.file) -> dict[str, str]:
    """Return GlobalId→kind map without touching geometry (fast)."""
    kinds: dict[str, str] = {}
    for ifc_class, kind in (
        ("IfcWall", "wall"),
        ("IfcSlab", "slab"),
        ("IfcAudioVisualAppliance", "camera"),
    ):
        for elem in model.by_type(ifc_class):
            kinds[elem.GlobalId] = kind
    return kinds


def build_geometry(
    model: ifcopenshell.file, element_kinds: dict[str, str]
) -> trimesh.Scene:
    """Iterate all products with geometry into a trimesh.Scene; mesh node names = GlobalId."""
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)

    scene = trimesh.Scene()

    cpu = max(1, multiprocessing.cpu_count() - 1)
    iterator = ifcopenshell.geom.iterator(settings, model, cpu)
    if not iterator.initialize():
        raise RuntimeError("ifcopenshell geometry iterator failed to initialize")

    while True:
        shape = iterator.get()
        element = model.by_id(shape.id)
        kind = element_kinds.get(element.GlobalId)
        if kind is None:
            if not iterator.next():
                break
            continue

        verts = np.asarray(shape.geometry.verts, dtype=np.float64).reshape(-1, 3)
        faces = np.asarray(shape.geometry.faces, dtype=np.int64).reshape(-1, 3)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
        mesh.metadata.update(
            {
                "globalId": element.GlobalId,
                "ifcType": element.is_a(),
                "name": element.Name or "",
                "kind": kind,
            }
        )
        scene.add_geometry(mesh, node_name=element.GlobalId, geom_name=element.GlobalId)

        if not iterator.next():
            break

    return scene


def extract_camera_props(elem) -> dict:
    psets = ifcopenshell.util.element.get_psets(elem) or {}
    props: dict = {}
    for _pset_name, pset in psets.items():
        if isinstance(pset, dict):
            props.update(pset)
    return props


def build_metadata(
    model: ifcopenshell.file, element_kinds: dict[str, str] | None = None
) -> dict:
    if element_kinds is None:
        element_kinds = collect_element_kinds(model)

    cameras: list[dict] = []
    element_to_floor: dict[str, str] = {}

    storeys_raw = sorted(
        model.by_type("IfcBuildingStorey"),
        key=lambda s: _storey_elevation(s),
    )

    storeys: list[dict] = []
    for storey in storeys_raw:
        elevation = _storey_elevation(storey)
        element_ids: list[str] = []
        for rel in getattr(storey, "ContainsElements", []) or []:
            for child in rel.RelatedElements:
                element_ids.append(child.GlobalId)
                element_to_floor[child.GlobalId] = storey.Name
        storeys.append(
            {
                "globalId": storey.GlobalId,
                "name": storey.Name,
                "elevation": float(elevation),
                "elementIds": element_ids,
            }
        )

    for cam in model.by_type("IfcAudioVisualAppliance"):
        if getattr(cam, "PredefinedType", None) and str(cam.PredefinedType) != "CAMERA":
            continue
        props = extract_camera_props(cam)
        cameras.append(
            {
                "globalId": cam.GlobalId,
                "name": cam.Name or "",
                "floor": element_to_floor.get(cam.GlobalId, ""),
                "cameraId": props.get("CameraID", ""),
                "model": props.get("Model", ""),
                "ipAddress": props.get("IPAddress", ""),
                "rtspUrl": props.get("RTSPUrl", ""),
                "resolution": props.get("Resolution", ""),
                "installLocation": props.get("InstallLocation", ""),
            }
        )

    cameras.sort(key=lambda c: c["cameraId"] or c["name"])

    return {
        "cameras": cameras,
        "storeys": storeys,
        "elementToFloor": element_to_floor,
        "elementKind": element_kinds,
    }


def _storey_elevation(storey) -> float:
    placement = getattr(storey, "ObjectPlacement", None)
    if placement is None:
        return 0.0
    try:
        rel = placement.RelativePlacement
        loc = rel.Location.Coordinates
        return float(loc[2]) if len(loc) >= 3 else 0.0
    except Exception:
        return 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="把 smart_building.ifc 轉成 GLB 與 metadata.json")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    out_dir = parser.parse_args().out_dir
    glb_out = out_dir / "smart_building.glb"
    meta_out = out_dir / "metadata.json"

    if not IFC_PATH.exists():
        raise FileNotFoundError(f"IFC source not found: {IFC_PATH}")

    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/3] Opening {IFC_PATH.name} ...")
    model = ifcopenshell.open(str(IFC_PATH))

    print("[2/3] Building geometry ...")
    element_kinds = collect_element_kinds(model)
    scene = build_geometry(model, element_kinds)
    print(f"      → {len(element_kinds)} meshes")

    print(f"      Exporting GLB → {glb_out}")
    glb_bytes = scene.export(file_type="glb")
    glb_out.write_bytes(glb_bytes)

    print("[3/3] Building metadata.json ...")
    meta = build_metadata(model, element_kinds)
    meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"      → {len(meta['cameras'])} cameras, "
        f"{len(meta['storeys'])} storeys, "
        f"{len(meta['elementToFloor'])} element mappings"
    )

    print("Done.")


if __name__ == "__main__":
    main()
