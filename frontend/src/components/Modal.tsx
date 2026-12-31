import { X } from "lucide-react";
import { type ReactNode, useEffect, useId, useLayoutEffect, useRef } from "react";

interface Props {
  title: string;
  kind: "drawer" | "confirm";
  onClose: () => void;
  /** 處理中：不接受關閉，避免失敗時看不到結果 */
  busy?: boolean;
  children: ReactNode;
}

/** 以原生 <dialog> 提供焦點限制、Esc 關閉與關閉後還原焦點。 */
export function Modal({ title, kind, onClose, busy = false, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const requestClose = useRef(onClose);
  useEffect(() => {
    requestClose.current = busy ? () => {} : onClose;
  });

  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    let mounted = true;
    const cancel = (event: Event) => {
      if (event.target !== dialog) return;
      event.preventDefault();
      requestClose.current();
    };
    // 連按兩次 Esc 時瀏覽器會強制關閉；重新開啟，由 onClose 決定是否真的關閉
    const close = (event: Event) => {
      // close 事件是非同步的：StrictMode 重新掛載後，會收到上一次關閉的事件
      if (!mounted || dialog.open || event.target !== dialog) return;
      dialog.showModal();
      requestClose.current();
    };
    dialog.addEventListener("cancel", cancel);
    dialog.addEventListener("close", close);
    return () => {
      mounted = false;
      dialog.removeEventListener("cancel", cancel);
      dialog.removeEventListener("close", close);
      dialog.close();
    };
  }, []);

  return (
    <dialog ref={ref} className={`modal modal-${kind}`} aria-labelledby={titleId}>
      <header className="modal-header">
        <h2 id={titleId}>{title}</h2>
        <button type="button" className="icon-button" onClick={onClose} disabled={busy} aria-label="關閉">
          <X aria-hidden />
        </button>
      </header>
      {children}
    </dialog>
  );
}
