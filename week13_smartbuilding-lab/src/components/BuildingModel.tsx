import React, { useEffect, useMemo } from 'react'
import { useGLTF } from '@react-three/drei'
import { Mesh, MeshStandardMaterial, Object3D } from 'three'
import { useViewStore } from '../store/viewStore'
import { Metadata } from '../types'

function isMeshWithMaterial(object: Object3D): object is Mesh {
  return (object as Mesh).isMesh === true
}

function colorFromGlobalId(globalId: string) {
  const palette = ['#d14343', '#d17f43', '#d1c043', '#58b85a', '#3aa1c9', '#6a6dd6', '#b05ad6']
  let hash = 0
  for (let i = 0; i < globalId.length; i += 1) {
    hash = (hash * 31 + globalId.charCodeAt(i)) >>> 0
  }
  return palette[hash % palette.length]
}

export default function BuildingModel({ metadata }: { metadata: Metadata }) {
  const gltf = useGLTF('/smart_building.glb')
  const scene = useMemo(() => gltf.scene.clone(true), [gltf.scene])

  const isolatedFloor = useViewStore((s) => s.isolatedFloor)
  const selectedGlobalId = useViewStore((s) => s.selectedGlobalId)
  const setSelectedGlobalId = useViewStore((s) => s.setSelectedGlobalId)
  const wallMode = useViewStore((s) => s.wallMode)

  useEffect(() => {
    scene.traverse((obj) => {
      if (!isMeshWithMaterial(obj)) return

      const materials = Array.isArray(obj.material) ? obj.material : [obj.material]
      const cloned = materials.map((mat) => mat.clone())
      obj.material = Array.isArray(obj.material) ? cloned : cloned[0]
      obj.userData.globalId = obj.name
    })
  }, [scene])

  useEffect(() => {
    scene.traverse((obj) => {
      if (!isMeshWithMaterial(obj)) return

      const globalId = obj.userData.globalId as string | undefined
      if (!globalId) return

      const floor = metadata.elementToFloor[globalId]
      const kind = metadata.elementKind[globalId]
      const visible = !isolatedFloor || floor === isolatedFloor
      obj.visible = visible

      const materials = Array.isArray(obj.material) ? obj.material : [obj.material]
      for (const mat of materials) {
        const std = mat as MeshStandardMaterial
        mat.transparent = false
        mat.opacity = 1
        mat.depthWrite = true
        std.wireframe = false

        if ('emissiveIntensity' in std) {
          std.emissive.set('#000000')
          std.emissiveIntensity = 0
        }

        if (kind === 'wall') {
          if (wallMode === 'translucent') {
            mat.transparent = true
            mat.opacity = 0.25
            mat.depthWrite = false
          }
          if (wallMode === 'wireframe') {
            std.wireframe = true
          }
        }

        if (kind === 'camera' && 'color' in mat) {
          ;(mat as MeshStandardMaterial).color.set(colorFromGlobalId(globalId))
        }

        if (kind === 'camera' && selectedGlobalId === globalId && 'emissiveIntensity' in std) {
          std.emissive.set('#ff5500')
          std.emissiveIntensity = 0.9
        }
      }
    })
  }, [scene, metadata, isolatedFloor, wallMode, selectedGlobalId])

  return (
    <group
      rotation={[-Math.PI / 2, 0, 0]}
      onPointerDown={(event) => {
        event.stopPropagation()
        const nearest = event.intersections[0]
        const globalId = nearest?.object?.name

        if (!globalId || metadata.elementKind[globalId] !== 'camera') {
          setSelectedGlobalId(null)
          return
        }

        setSelectedGlobalId(globalId)
      }}
      onPointerMissed={() => setSelectedGlobalId(null)}
    >
      <primitive object={scene} />
    </group>
  )
}

useGLTF.preload('/smart_building.glb')
