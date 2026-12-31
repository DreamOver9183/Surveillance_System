import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";
import { api } from "./client";
import type { Camera, DeviceInput } from "./types";

const DEVICES = ["devices"];
const SUMMARY = ["summary"];

/** 裝置清單與即時狀態。背景更新失敗時保留舊資料，並以 staleSince 告知。 */
export function useCameras() {
  // 裝置也可能由 Agent 或其他分頁修改，因此定期更新
  const devices = useQuery({
    queryKey: DEVICES,
    queryFn: ({ signal }) => api.devices(signal),
    refetchInterval: 10_000,
  });
  const summary = useQuery({
    queryKey: SUMMARY,
    queryFn: ({ signal }) => api.summary(signal),
    refetchInterval: 2_000,
  });

  const cameras = useMemo<Camera[] | undefined>(() => {
    if (!devices.data || !summary.data) return undefined;
    const runtime = new Map(summary.data.devices.map((item) => [item.id, item]));
    return devices.data.map((device) => ({ ...device, runtime: runtime.get(device.id) }));
  }, [devices.data, summary.data]);

  const failed = [devices, summary].filter((query) => query.isError);
  return {
    cameras,
    sharedSource: summary.data?.rtsp_url ?? null,
    error: failed[0]?.error ?? null,
    staleSince: cameras && failed.length ? Math.min(...failed.map((query) => query.dataUpdatedAt)) : null,
    retrying: devices.isFetching || summary.isFetching,
    retry: () => {
      void devices.refetch();
      void summary.refetch();
    },
  };
}

function useRefresh() {
  const client = useQueryClient();
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: DEVICES }),
      client.invalidateQueries({ queryKey: SUMMARY }),
    ]);
}

export function useSaveDevice() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: DeviceInput }) =>
      id === undefined ? api.create(input) : api.update(id, input),
    onSuccess: refresh,
  });
}

export function useDeleteDevice() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: api.remove, onSuccess: refresh });
}

export function useSetDetection(id: number) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (enabled: boolean) => api.setDetection(id, enabled),
    onSettled: refresh,
  });
}

export function useReconnect(id: number) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: () => api.reconnect(id), onSettled: refresh });
}
