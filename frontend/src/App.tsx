import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "./core/auth/AuthContext";
import { ProtectedRoute } from "./core/auth/ProtectedRoute";
import { AppShell } from "./core/layout/AppShell";
import { LoginPage } from "./core/pages/LoginPage";
import { WorkspaceHomePage } from "./core/pages/WorkspaceHomePage";
import { REGISTERED_MODULES } from "./modules/registry";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />

            <Route
              element={
                <ProtectedRoute>
                  <AppShell />
                </ProtectedRoute>
              }
            >
              <Route path="/" element={<WorkspaceHomePage />} />

              {REGISTERED_MODULES.flatMap((mod) =>
                mod.routes.map((r) => (
                  <Route
                    key={`${mod.id}:${r.path}`}
                    path={r.path}
                    element={
                      <ProtectedRoute allowedRoles={r.allowedRoles}>
                        {r.element}
                      </ProtectedRoute>
                    }
                  />
                ))
              )}
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
