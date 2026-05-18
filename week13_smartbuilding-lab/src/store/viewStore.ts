import create from 'zustand'
import { WallMode } from '../types'

interface ViewState {
  selectedGlobalId: string | null
  isolatedFloor: string | null
  wallMode: WallMode
  setSelectedGlobalId: (id: string | null) => void
  setIsolatedFloor: (floor: string | null) => void
  setWallMode: (mode: WallMode) => void
}

export const useViewStore = create<ViewState>((set) => ({
  selectedGlobalId: null,
  isolatedFloor: null,
  wallMode: 'solid',
  setSelectedGlobalId: (id) => set({ selectedGlobalId: id }),
  setIsolatedFloor: (floor) => set({ isolatedFloor: floor }),
  setWallMode: (mode) => set({ wallMode: mode }),
}))
