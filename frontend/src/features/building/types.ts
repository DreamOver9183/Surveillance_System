/** 由 week13_smartbuilding-lab/tools/convert_ifc.py 從 IFC 產生 */
export type WallMode = "solid" | "translucent" | "wireframe";

export interface CameraMeta {
  globalId: string;
  name: string;
  floor: string;
  cameraId: string;
  model: string;
  ipAddress: string;
  rtspUrl: string;
  resolution: string;
  installLocation: string;
}

export interface StoreyMeta {
  globalId: string;
  name: string;
  elevation: number;
  elementIds: string[];
}

export interface Metadata {
  cameras: CameraMeta[];
  storeys: StoreyMeta[];
  elementToFloor: Record<string, string>;
  elementKind: Record<string, "wall" | "slab" | "camera">;
}
