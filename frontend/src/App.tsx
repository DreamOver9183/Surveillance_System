import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ApiError } from "./api/errors";
import { Layout } from "./components/Layout";
import { ToastProvider } from "./components/Toast";
import { BuildingPage } from "./pages/BuildingPage";
import { DevicesPage } from "./pages/DevicesPage";
import { WallPage } from "./pages/WallPage";

const queryClient = new QueryClient({
  // networkMode：服務在本機，與是否連上網際網路無關
  defaultOptions: {
    queries: {
      // 逾時已經等了很久，直接回報
      retry: (failures, error) => failures < 1 && !(error instanceof ApiError && error.status === 408),
      retryDelay: 500,
      networkMode: "always",
    },
    mutations: { networkMode: "always" },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<WallPage />} />
              <Route path="floors" element={<BuildingPage />} />
              <Route path="devices" element={<DevicesPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
}
