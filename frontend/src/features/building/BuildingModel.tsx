import { useGLTF } from "@react-three/drei";
import { type ThreeEvent, useThree } from "@react-three/fiber";
import { type RefObject, useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { Box3, type BufferAttribute, type Group, type Mesh, MeshStandardMaterial, type Object3D, PerspectiveCamera, Vector3 } from "three";
import type { Tone } from "../../lib/status";
import { pickCamera } from "./pick";
import type { Metadata } from "./types";
import { useViewStore } from "./viewStore";

export const MODEL_URL = "/building/smart_building.glb";

// 與 tokens.css 的狀態色一致；three 無法直接讀取 CSS 變數
const CAMERA_COLORS: Record<Tone | "unlinked", string> = {
  ok: "#7fd3a0",
  busy: "#f0c75e",
  bad: "#ff9a85",
  idle: "#adb7b8",
  unlinked: "#e9eceb",
};
const SELECTED_COLOR = "#9fd0ff";
const SURFACE_COLORS = { wall: "#a3b1b7", slab: "#5b686e" };

// 攝影機只有約 30 公分，照實際大小在整棟的視角下看不到
const CAMERA_SCALE = 3;
const SELECTED_SCALE = 5;

const VIEW_DIRECTION = new Vector3(0.75, 0.55, 1).normalize();
const FRAME_MARGIN = 1.08;
const CLICK_TOLERANCE = 4;

const isMesh = (object: Object3D): object is Mesh<Mesh["geometry"], MeshStandardMaterial> =>
  (object as Mesh).isMesh === true;

interface Props {
  metadata: Metadata;
  /** GlobalId → 連結裝置的連線狀態；沒有連結的不在其中 */
  tones: Map<string, Tone>;
}

export function BuildingModel({ metadata, tones }: Props) {
  // 模型沒有使用 Draco 或 Meshopt 壓縮；停用後不會向外部 CDN 下載解碼器
  const gltf = useGLTF(MODEL_URL, false, false);
  const group = useRef<Group>(null);
  const invalidate = useThree((state) => state.invalidate);
  const { isolatedFloor, selectedGlobalId, wallMode, select } = useViewStore();

  const meshes = useMemo(() => {
    const scene = gltf.scene.clone(true);
    const found: Mesh<Mesh["geometry"], MeshStandardMaterial>[] = [];
    scene.traverse((object) => {
      if (!isMesh(object)) return;
      object.material = new MeshStandardMaterial({ roughness: 0.9, flatShading: true });
      if (metadata.elementKind[object.name] === "camera") {
        // 頂點是世界座標；移到原點後才能就地放大
        const center = new Box3().setFromBufferAttribute(object.geometry.attributes.position as BufferAttribute);
        const origin = center.getCenter(new Vector3());
        object.geometry = object.geometry.clone().translate(-origin.x, -origin.y, -origin.z);
        object.position.copy(origin);
      }
      found.push(object);
    });
    return { scene, all: found };
  }, [gltf.scene, metadata]);

  // 幾何由 useGLTF 快取共用；不釋放的話，three 掛在上面的監聽會留住每次建立的畫布
  useEffect(
    () => () => {
      for (const { geometry, material } of meshes.all) {
        geometry.dispose();
        material.dispose();
      }
    },
    [meshes],
  );

  const visible = useMemo(
    () => meshes.all.filter(({ name }) => !isolatedFloor || metadata.elementToFloor[name] === isolatedFloor),
    [meshes, metadata, isolatedFloor],
  );

  useEffect(() => {
    for (const mesh of meshes.all) {
      const { material, name: globalId } = mesh;
      const kind = metadata.elementKind[globalId];
      mesh.visible = visible.includes(mesh);

      const seeThrough = kind === "wall" && wallMode === "translucent";
      // 切換 transparent 後必須重新編譯材質，否則沒有效果
      if (material.transparent !== seeThrough) material.needsUpdate = true;
      material.transparent = seeThrough;
      material.opacity = seeThrough ? 0.22 : 1;
      material.depthWrite = !seeThrough;
      material.wireframe = kind === "wall" && wallMode === "wireframe";

      if (kind === "camera") {
        const selected = globalId === selectedGlobalId;
        const color = selected ? SELECTED_COLOR : CAMERA_COLORS[tones.get(globalId) ?? "unlinked"];
        // 只用自發光：不受光照影響，與介面上的狀態色完全相同
        material.color.set("#000000");
        material.emissive.set(color);
        mesh.scale.setScalar(selected ? SELECTED_SCALE : CAMERA_SCALE);
      } else {
        material.color.set(SURFACE_COLORS[kind] ?? SURFACE_COLORS.slab);
      }
    }
    invalidate();
  }, [meshes, visible, metadata, wallMode, selectedGlobalId, tones, invalidate]);

  useFraming(group, visible);

  const pick = (event: ThreeEvent<MouseEvent>) => {
    event.stopPropagation();
    if (event.delta > CLICK_TOLERANCE) return; // 拖曳旋轉視角，不是點選
    const hits = event.intersections.map(({ object }) => object).filter((object) => object.visible);
    select(pickCamera(hits.map(({ name }) => name), metadata.elementKind, wallMode));
  };

  return (
    // IFC 以 Z 軸向上，three.js 以 Y 軸向上
    <group ref={group} rotation={[-Math.PI / 2, 0, 0]} onClick={pick} onPointerMissed={() => select(null)}>
      <primitive object={meshes.scene} />
    </group>
  );
}

/** 載入時與切換樓層時，把鏡頭對準目前可見的範圍。 */
function useFraming(group: RefObject<Group>, visible: Object3D[]) {
  const camera = useThree((state) => state.camera);
  const controls = useThree((state) => state.controls) as { target: Vector3; update: () => void } | null;
  const invalidate = useThree((state) => state.invalidate);

  useLayoutEffect(() => {
    if (!controls || !group.current || !(camera instanceof PerspectiveCamera)) return;
    group.current.updateWorldMatrix(true, true);
    const box = new Box3();
    for (const mesh of visible) box.expandByObject(mesh);
    if (box.isEmpty()) return;

    const center = box.getCenter(new Vector3());
    const distance = distanceToFit(box, center, camera) * FRAME_MARGIN;
    camera.position.copy(center).addScaledVector(VIEW_DIRECTION, distance);
    camera.near = distance / 100;
    camera.far = distance * 10;
    camera.updateProjectionMatrix();
    controls.target.copy(center);
    controls.update();
    invalidate();
    // 之後的視窗縮放不重設視角，避免蓋掉使用者調整過的角度
  }, [camera, controls, visible, group, invalidate]);
}

/** 從 VIEW_DIRECTION 看過去，讓外框的八個角都在畫面內所需的距離。 */
function distanceToFit(box: Box3, center: Vector3, camera: PerspectiveCamera): number {
  const right = new Vector3().crossVectors(new Vector3(0, 1, 0), VIEW_DIRECTION).normalize();
  const up = new Vector3().crossVectors(VIEW_DIRECTION, right);
  const vertical = Math.tan((camera.fov * Math.PI) / 360);
  const horizontal = vertical * camera.aspect;

  let distance = 0;
  for (const x of [box.min.x, box.max.x]) {
    for (const y of [box.min.y, box.max.y]) {
      for (const z of [box.min.z, box.max.z]) {
        const corner = new Vector3(x, y, z).sub(center);
        const spread = Math.max(Math.abs(corner.dot(right)) / horizontal, Math.abs(corner.dot(up)) / vertical);
        distance = Math.max(distance, corner.dot(VIEW_DIRECTION) + spread);
      }
    }
  }
  return distance;
}
