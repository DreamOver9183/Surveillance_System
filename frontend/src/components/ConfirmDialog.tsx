import type { ReactNode } from "react";
import { messageOf } from "../api/errors";
import { Modal } from "./Modal";

interface Props {
  title: string;
  action: string;
  pending?: boolean;
  error?: unknown;
  onConfirm: () => void;
  onClose: () => void;
  children: ReactNode;
}

export function ConfirmDialog({ title, action, pending = false, error, onConfirm, onClose, children }: Props) {
  return (
    <Modal title={title} kind="confirm" onClose={onClose} busy={pending}>
      <p className="confirm-text">{children}</p>
      {error ? (
        <p className="notice notice-bad" role="alert">
          {messageOf(error)}
        </p>
      ) : null}
      <footer className="modal-actions">
        <button type="button" className="button" onClick={onClose} disabled={pending}>
          取消
        </button>
        <button type="button" className="button button-danger" onClick={onConfirm} disabled={pending}>
          {pending ? "處理中" : action}
        </button>
      </footer>
    </Modal>
  );
}
