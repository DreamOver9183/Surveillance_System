import type { ReactNode } from "react";
import { useMediaQuery } from "../lib/hooks";
import { Modal } from "./Modal";

interface Props {
  title: string | null;
  onClose: () => void;
  /** 寬螢幕沒有選取項目時的內容；省略時不顯示側欄 */
  empty?: ReactNode;
  children: ReactNode;
}

/** 詳細資訊：寬螢幕固定在右側，較窄時改為浮層。 */
export function DetailSurface({ title, onClose, empty, children }: Props) {
  const wide = useMediaQuery("(min-width: 1280px)");
  if (!wide) {
    return title === null ? null : (
      <Modal title={title} kind="drawer" onClose={onClose}>
        <div className="detail">{children}</div>
      </Modal>
    );
  }
  if (title === null && !empty) return null;
  return (
    <aside className="side" aria-label="詳細資訊">
      {title === null ? (
        empty
      ) : (
        <div className="detail">
          <h2>{title}</h2>
          {children}
        </div>
      )}
    </aside>
  );
}
