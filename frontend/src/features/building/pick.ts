import type { Metadata, WallMode } from "./types";

/**
 * 從由近到遠的可見物件中，決定點選到哪一台攝影機。
 * 牆面看得穿時略過牆面；樓板一直是實心的，不能選到它後面的攝影機。
 */
export function pickCamera(names: string[], kinds: Metadata["elementKind"], wallMode: WallMode): string | null {
  const target = wallMode === "solid" ? names[0] : names.find((name) => kinds[name] !== "wall");
  return target !== undefined && kinds[target] === "camera" ? target : null;
}
