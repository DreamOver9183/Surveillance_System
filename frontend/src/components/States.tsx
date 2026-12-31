import { RefreshCw, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { messageOf } from "../api/errors";
import type { useCameras } from "../api/queries";
import { formatTime } from "../lib/status";

type CameraQuery = ReturnType<typeof useCameras>;

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <h2>{title}</h2>
      {children}
    </div>
  );
}

function RetryButton({ query }: { query: CameraQuery }) {
  return (
    <button type="button" className="button" onClick={query.retry} disabled={query.retrying}>
      <RefreshCw aria-hidden />
      {query.retrying ? "重試中" : "重試"}
    </button>
  );
}

/** 有舊資料可看時的提示；畫面仍可操作。 */
export function StaleBanner({ query }: { query: CameraQuery }) {
  if (query.staleSince === null) return null;
  return (
    <div className="banner" role="alert">
      <TriangleAlert aria-hidden />
      <p>
        {messageOf(query.error)}目前顯示的是 {formatTime(query.staleSince)} 的狀態，系統會持續重試。
      </p>
      <RetryButton query={query} />
    </div>
  );
}

/** 尚無任何資料時的載入中與失敗畫面。 */
export function LoadState({ query }: { query: CameraQuery }) {
  if (!query.error) {
    return (
      <p className="loading" role="status">
        正在載入攝影機…
      </p>
    );
  }
  return (
    <div className="empty" role="alert">
      <h2>無法載入攝影機</h2>
      <p>{messageOf(query.error)}</p>
      <RetryButton query={query} />
    </div>
  );
}
