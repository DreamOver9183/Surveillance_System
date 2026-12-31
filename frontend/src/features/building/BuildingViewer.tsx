import { OrbitControls, useGLTF } from "@react-three/drei";
import { Canvas, useThree } from "@react-three/fiber";
import { Component, type ReactNode, Suspense, useEffect, useState } from "react";
import type { Tone } from "../../lib/status";
import { BuildingModel, MODEL_URL } from "./BuildingModel";
import type { Metadata } from "./types";
import { ViewControls } from "./ViewControls";

function supportsWebGL(): boolean {
  const context = document.createElement("canvas").getContext("webgl2");
  context?.getExtension("WEBGL_lose_context")?.loseContext();
  return context !== null;
}

interface Props {
  metadata: Metadata;
  tones: Map<string, Tone>;
}

/** 只有這個檔案（與它匯入的模型）使用 three，由頁面延後載入。 */
export default function BuildingViewer(props: Props) {
  const [supported] = useState(supportsWebGL);
  const [lost, setLost] = useState(false);
  const [attempt, setAttempt] = useState(0);

  if (!supported) {
    return (
      <Unavailable title="這個瀏覽器無法顯示 3D 模型">
        請確認已開啟硬體加速。樓層清單仍可用來查看和連結攝影機。
      </Unavailable>
    );
  }

  const retry = () => {
    useGLTF.clear(MODEL_URL);
    setLost(false);
    setAttempt((value) => value + 1);
  };

  return (
    <ModelErrorBoundary key={attempt} onRetry={retry}>
      <Canvas flat frameloop="demand" dpr={[1, 2]} camera={{ fov: 35 }} fallback={null}>
        <ContextWatcher onChange={setLost} />
        <ambientLight intensity={1} />
        <directionalLight position={[60, 90, 40]} intensity={1.8} />
        <directionalLight position={[-60, 30, -50]} intensity={0.6} />
        <Suspense fallback={null}>
          <BuildingModel {...props} />
        </Suspense>
        <OrbitControls makeDefault enableDamping={false} />
      </Canvas>
      {lost ? (
        <Unavailable title="3D 畫面已中斷" onRetry={retry}>
          顯示卡資源被系統收回。樓層清單仍可使用。
        </Unavailable>
      ) : (
        <ViewControls />
      )}
    </ModelErrorBoundary>
  );
}

/** context lost 是 DOM 事件，ErrorBoundary 攔不到。 */
function ContextWatcher({ onChange }: { onChange: (lost: boolean) => void }) {
  const canvas = useThree((state) => state.gl.domElement);
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    const lost = (event: Event) => {
      event.preventDefault(); // 允許瀏覽器之後還原
      onChange(true);
    };
    const restored = () => {
      onChange(false);
      invalidate();
    };
    canvas.addEventListener("webglcontextlost", lost);
    canvas.addEventListener("webglcontextrestored", restored);
    return () => {
      canvas.removeEventListener("webglcontextlost", lost);
      canvas.removeEventListener("webglcontextrestored", restored);
    };
  }, [canvas, invalidate, onChange]);
  return null;
}

class ModelErrorBoundary extends Component<{ onRetry: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <Unavailable title="無法載入 3D 模型" onRetry={this.props.onRetry}>
        請確認前端服務正常，然後重試。樓層清單仍可使用。
      </Unavailable>
    );
  }
}

interface UnavailableProps {
  title: string;
  onRetry?: () => void;
  children: ReactNode;
}

export function Unavailable({ title, onRetry, children }: UnavailableProps) {
  return (
    <div className="viewer-message" role="alert">
      <h2>{title}</h2>
      <p>{children}</p>
      {onRetry && (
        <button type="button" className="button" onClick={onRetry}>
          重試
        </button>
      )}
    </div>
  );
}
