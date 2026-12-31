import { createContext, type ReactNode, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";

const ToastContext = createContext<(message: string) => void>(() => {});
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ message: string } | null>(null);
  const show = useCallback((message: string) => setToast({ message }), []);

  // popover 與 <dialog> 同在最上層，後開的在上面；每次通知都重新開啟，才不會被抽屜蓋住
  const region = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const element = region.current!;
    element.showPopover();
    return () => element.hidePopover();
  }, [toast]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5_000);
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div ref={region} className="toast-region" role="status" {...{ popover: "manual" }}>
        {toast && <p className="toast">{toast.message}</p>}
      </div>
    </ToastContext.Provider>
  );
}
