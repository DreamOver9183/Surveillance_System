import { useState } from "react";
import { useDeleteDevice } from "../../api/queries";
import type { Device } from "../../api/types";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { type DeviceDraft, DeviceForm } from "./DeviceForm";
import { useToast } from "../../components/Toast";

type Dialog =
  | { kind: "create"; draft?: DeviceDraft }
  | { kind: "edit"; device: Device }
  | { kind: "delete"; device: Device };

interface Options {
  onSaved?: (device: Device) => void;
  onDeleted?: () => void;
}

/** 新增、編輯、刪除的對話框，各頁共用。把 element 放進頁面即可。 */
export function useDeviceDialogs({ onSaved, onDeleted }: Options = {}) {
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const close = () => setDialog(null);

  let element = null;
  if (dialog?.kind === "delete") {
    element = <DeleteDialog device={dialog.device} onClose={close} onDeleted={onDeleted} />;
  } else if (dialog?.kind === "edit") {
    element = <DeviceForm device={dialog.device} onClose={close} onSaved={onSaved} />;
  } else if (dialog) {
    element = <DeviceForm draft={dialog.draft} onClose={close} onSaved={onSaved} />;
  }

  return {
    element,
    create: (draft?: DeviceDraft) => setDialog({ kind: "create", draft }),
    edit: (device: Device) => setDialog({ kind: "edit", device }),
    remove: (device: Device) => setDialog({ kind: "delete", device }),
  };
}

function DeleteDialog({ device, onClose, onDeleted }: { device: Device; onClose: () => void; onDeleted?: () => void }) {
  const mutation = useDeleteDevice();
  const toast = useToast();
  return (
    <ConfirmDialog
      title={`刪除「${device.name}」？`}
      action="刪除攝影機"
      pending={mutation.isPending}
      error={mutation.error}
      onClose={onClose}
      onConfirm={() =>
        mutation.mutate(device.id, {
          onSuccess: () => {
            toast(`已刪除「${device.name}」`);
            onDeleted?.();
            onClose();
          },
        })
      }
    >
      裝置資料會永久移除，無法復原，正在觀看的畫面也會中斷。若只是暫時不監看，可以改把狀態設為「停用」。
    </ConfirmDialog>
  );
}
