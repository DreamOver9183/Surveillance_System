import React from 'react'
import { useViewStore } from '../store/viewStore'
import { Metadata } from '../types'

export default function PropertyPanel({ metadata }: { metadata: Metadata }) {
  const selected = useViewStore((s) => s.selectedGlobalId)
  const setSelected = useViewStore((s) => s.setSelectedGlobalId)
  const camera = metadata.cameras.find((item) => item.globalId === selected)

  if (!selected || !camera) return null

  return (
    <aside className="panel panel-right">
      <button onClick={() => setSelected(null)} className="btn-close" type="button">
        Close
      </button>
      <h3 className="panel-title">Camera Properties</h3>
      <div className="kv-list">
        <div><strong>CameraID:</strong> {camera.cameraId}</div>
        <div><strong>Floor:</strong> {camera.floor}</div>
        <div><strong>Model:</strong> {camera.model}</div>
        <div><strong>IPAddress:</strong> {camera.ipAddress}</div>
        <div className="mono"><strong>RTSPUrl:</strong> {camera.rtspUrl}</div>
        <div><strong>Resolution:</strong> {camera.resolution}</div>
        <div><strong>InstallLocation:</strong> {camera.installLocation}</div>
      </div>
    </aside>
  )
}
