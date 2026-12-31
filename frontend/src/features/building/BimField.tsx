import { useCameras } from "../../api/queries";
import type { Device } from "../../api/types";
import type { ControlProps } from "../../components/DeviceForm";
import { useBuilding } from "./useBuilding";

export function useBimHint(value: string | null): string {
  const building = useBuilding();
  if (building.isError) return "無法載入建築物資料，這次儲存不會變更 3D 對應。";
  if (building.data && value && !building.data.cameras.some((camera) => camera.globalId === value)) {
    return "原本對應的 3D 物件已不存在，請改選其他攝影機，或選「不對應」清除。";
  }
  return "選擇後，可在 3D 樓層頁看到這台裝置的即時狀態。";
}

interface Props {
  control: ControlProps;
  device?: Device;
  value: string | null;
  onChange: (value: string | null) => void;
}

export function BimSelect({ control, device, value, onChange }: Props) {
  const building = useBuilding();
  const { cameras = [] } = useCameras();
  const owners = new Map(
    cameras.filter((camera) => camera.id !== device?.id).map((camera) => [camera.bim_global_id, camera.name]),
  );
  const options = building.data?.cameras ?? [];
  const missing = value !== null && !options.some((camera) => camera.globalId === value);

  return (
    <select
      {...control}
      disabled={!building.data}
      value={value ?? ""}
      onChange={(event) => onChange(event.target.value || null)}
    >
      <option value="">不對應</option>
      {missing && <option value={value}>{building.data ? "對應已失效" : "維持目前的對應"}</option>}
      {options.map(({ globalId, name, floor }) => {
        const owner = owners.get(globalId);
        return (
          <option key={globalId} value={globalId} disabled={owner !== undefined}>
            {name}（{floor}）{owner !== undefined && `已由「${owner}」使用`}
          </option>
        );
      })}
    </select>
  );
}
