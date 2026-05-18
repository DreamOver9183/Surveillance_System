import React from 'react'
import { useViewStore } from '../store/viewStore'

export default function ViewControls() {
  const wallMode = useViewStore((s) => s.wallMode)
  const setWallMode = useViewStore((s) => s.setWallMode)

  return (
    <div className="view-controls">
      <div className="view-controls-title">Wall Mode</div>
      <div className="view-controls-actions">
        <button onClick={() => setWallMode('solid')} disabled={wallMode === 'solid'} className="btn" type="button">
          Solid
        </button>
        <button onClick={() => setWallMode('translucent')} disabled={wallMode === 'translucent'} className="btn" type="button">
          Translucent
        </button>
        <button onClick={() => setWallMode('wireframe')} disabled={wallMode === 'wireframe'} className="btn" type="button">
          Wireframe
        </button>
      </div>
    </div>
  )
}
