import type { ReactNode } from "react";
import { useLayoutQuery } from "../lib/hooks";
import { Modal } from "./Modal";

interface Props {
  title: string | null;
  onClose: () => void;
  /** 寬螢幕沒有選取項目時的內容；省略時不顯示側欄 */
  empty?: ReactNode;
  /** 主要內容需要較多空間時使用較窄的側欄 */
  narrow?: boolean;
  /** 有表單開啟時不切換版面，避免浮層蓋住表單 */
  frozen: boolean;
  children: ReactNode;
}

/** 詳細資訊：寬螢幕固定在右側，較窄時改為浮層。 */
export function DetailSurface({ title, onClose, empty, narrow = false, frozen, children }: Props) {
  const wide = useLayoutQuery("(min-width: 1280px)", frozen);
  if (!wide) {
    return title === null ? null : (
      <Modal title={title} kind="drawer" onClose={onClose}>
        <div className="detail">{children}</div>
      </Modal>
    );
  }
  if (title === null && !empty) return null;
  return (
    <aside className={narrow ? "side side-narrow" : "side"} aria-label="詳細資訊">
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
