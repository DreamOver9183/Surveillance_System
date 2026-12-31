import { Link2Off } from "lucide-react";
import type { Camera } from "../../api/types";
import { ConnectionLabel } from "../../components/StatusLabel";
import type { Metadata } from "./types";
import { useViewStore } from "./viewStore";

interface Props {
  metadata: Metadata;
  /** GlobalId → 連結的裝置 */
  linked: Map<string, Camera>;
}

/**
 * 樓層與攝影機清單，由高到低。
 * 畫布無法用鍵盤操作，也可能無法顯示，因此這份清單一直都在，功能與點選模型相同。
 */
export function FloorSidebar({ metadata, linked }: Props) {
  const { isolatedFloor, isolate, selectedGlobalId, select } = useViewStore();
  const storeys = [...metadata.storeys].sort((a, b) => b.elevation - a.elevation);

  return (
    <section className="floors" aria-label="樓層與攝影機">
      <button type="button" className="floor-all" aria-pressed={isolatedFloor === null} onClick={() => isolate(null)}>
        顯示整棟
      </button>
      <ul>
        {storeys.map(({ globalId, name }) => (
          <li key={globalId}>
            <button
              type="button"
              className="floor"
              aria-label={`只顯示 ${name}`}
              aria-pressed={isolatedFloor === name}
              onClick={() => isolate(isolatedFloor === name ? null : name)}
            >
              {name}
            </button>
            <div>
              {metadata.cameras
                .filter((camera) => camera.floor === name)
                .map((camera) => {
                  const device = linked.get(camera.globalId);
                  return (
                    <button
                      key={camera.globalId}
                      type="button"
                      className="floor-camera"
                      aria-pressed={selectedGlobalId === camera.globalId}
                      onClick={() => select(camera.globalId)}
                    >
                      <span>{device?.name ?? camera.name}</span>
                      {device ? (
                        <ConnectionLabel camera={device} />
                      ) : (
                        <span className="status status-idle">
                          <Link2Off aria-hidden />
                          未連結
                        </span>
                      )}
                    </button>
                  );
                })}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
