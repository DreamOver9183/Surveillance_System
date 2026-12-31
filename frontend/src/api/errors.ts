/** 訊息可直接顯示給使用者；fields 為各欄位的錯誤。 */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ErrorItem {
  loc: (string | number)[];
  msg: string;
}

export function networkError(): ApiError {
  return new ApiError("連不上伺服器。請確認 Docker 中的服務正在執行，然後重試。", 0);
}

export function timeoutError(writing: boolean): ApiError {
  const advice = writing ? "變更可能已經生效，請先確認再重試。" : "請確認後端與資料庫正常，然後重試。";
  return new ApiError(`伺服器沒有在 10 秒內回應。${advice}`, 408);
}

export async function errorFromResponse(response: Response): Promise<ApiError> {
  const { status } = response;
  let detail: unknown;
  try {
    detail = (await response.json())?.detail;
  } catch {
    // nginx 的 502、504 是 HTML
  }

  if (typeof detail === "string") return new ApiError(detail, status);

  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    const general: string[] = [];
    for (const { loc, msg } of detail as ErrorItem[]) {
      if (loc[0] === "body" && loc.length > 1) fields[String(loc[1])] = msg;
      else general.push(msg);
    }
    const message = general.join("；") || "有欄位需要修正，請查看標示的項目。";
    return new ApiError(message, status, fields);
  }

  if (status >= 502 && status <= 504) {
    return new ApiError(`後端服務沒有回應（${status}）。可能正在重新啟動，請稍候再試。`, status);
  }
  return new ApiError(`伺服器發生錯誤（${status}）。請稍候再試，或查看後端日誌。`, status);
}

export function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "發生未預期的錯誤，請重新整理頁面。";
}
