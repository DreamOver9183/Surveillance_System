import { create } from "zustand";
import type { WallMode } from "./types";

interface ViewState {
  selectedGlobalId: string | null;
  isolatedFloor: string | null;
  wallMode: WallMode;
  select: (globalId: string | null) => void;
  isolate: (floor: string | null) => void;
  setWallMode: (mode: WallMode) => void;
}

export const useViewStore = create<ViewState>((set) => ({
  selectedGlobalId: null,
  isolatedFloor: null,
  wallMode: "solid",
  select: (selectedGlobalId) => set({ selectedGlobalId }),
  isolate: (isolatedFloor) => set({ isolatedFloor }),
  setWallMode: (wallMode) => set({ wallMode }),
}));
