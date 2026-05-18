import React from 'react'
import { useViewStore } from '../store/viewStore'
import { StoreyMeta } from '../types'

export default function FloorSidebar({
  storeys,
}: {
  storeys: StoreyMeta[]
}) {
  const isolatedFloor = useViewStore((s) => s.isolatedFloor)
  const setIsolatedFloor = useViewStore((s) => s.setIsolatedFloor)

  // sort by elevation desc
  const sorted = [...storeys].sort((a, b) => b.elevation - a.elevation)

  return (
    <aside className="panel panel-left">
      <h3 className="panel-title">Floors</h3>
      <button onClick={() => setIsolatedFloor(null)} className="btn" type="button">
        Show All
      </button>
      <ul className="floor-list">
        {sorted.map((storey) => {
          const name = storey.name
          const active = isolatedFloor === name
          return (
            <li key={storey.globalId}>
              <button
                onClick={() => setIsolatedFloor(active ? null : name)}
                className={`btn btn-floor${active ? ' is-active' : ''}`}
                type="button"
              >
                {name} - {storey.elevation.toFixed(1)}m
              </button>
            </li>
          )
        })}
      </ul>
    </aside>
  )
}
