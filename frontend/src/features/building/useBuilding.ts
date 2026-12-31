import { useQuery } from "@tanstack/react-query";
import { ApiError, networkError } from "../../api/errors";
import type { Metadata } from "./types";

async function loadMetadata(): Promise<Metadata> {
  const response = await fetch("/building/metadata.json").catch(() => {
    throw networkError();
  });
  try {
    if (response.ok) return await response.json();
  } catch {
    // 內容不是 JSON，與檔案不存在同樣處理
  }
  throw new ApiError("無法讀取建築物資料（metadata.json）。請重新執行 IFC 轉檔並重建前端。", response.status);
}

/** 建築物的樓層與攝影機資料。不含 three，裝置表單也會使用。 */
export function useBuilding() {
  return useQuery({ queryKey: ["building"], queryFn: loadMetadata, staleTime: Infinity });
}
