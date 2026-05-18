import React, { Suspense } from 'react'
import BuildingModel from './components/BuildingModel'
import FloorSidebar from './components/FloorSidebar'
import PropertyPanel from './components/PropertyPanel'
import ViewControls from './components/ViewControls'
import { Canvas } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import { Metadata } from './types'

function createMetadataResource() {
  let status: 'pending' | 'success' | 'error' = 'pending'
  let response: Metadata
  let error: unknown

  const suspender = fetch('/metadata.json')
    .then((res) => {
      if (!res.ok) {
        throw new Error(`Failed to fetch metadata.json: ${res.status}`)
      }
      return res.json() as Promise<Metadata>
    })
    .then((data) => {
      status = 'success'
      response = data
    })
    .catch((err) => {
      status = 'error'
      error = err
    })

  return {
    read(): Metadata {
      if (status === 'pending') throw suspender
      if (status === 'error') throw error
      return response
    },
  }
}

const metadataResource = createMetadataResource()

function AppContent() {
  const metadata = metadataResource.read()

  return (
    <div className="app-shell">
      <FloorSidebar storeys={metadata.storeys} />

      <div className="viewer-pane">
        <Canvas camera={{ position: [0, 40, 120], fov: 40 }}>
          <ambientLight intensity={0.6} />
          <directionalLight position={[50, 100, 50]} intensity={1} />

          <Suspense fallback={null}>
            <BuildingModel metadata={metadata} />
          </Suspense>

          <OrbitControls enableDamping />
        </Canvas>

        <ViewControls />
      </div>

      <PropertyPanel metadata={metadata} />
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<div className="loading">Loading metadata...</div>}>
      <AppContent />
    </Suspense>
  )
}
