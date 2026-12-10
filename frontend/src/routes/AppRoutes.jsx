import { Suspense, lazy, useEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { loadingTracker } from "../store/loadingTracker";
import { ProtectedRoute } from "./ProtectedRoute";

const LoginPage = lazy(() =>
  import("../features/auth/pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const ForceChangePasswordPage = lazy(() =>
  import("../features/auth/pages/ForceChangePasswordPage").then((m) => ({
    default: m.ForceChangePasswordPage,
  }))
);
const DashboardPage = lazy(() =>
  import("../features/dashboard/pages/DashboardPage").then((m) => ({
    default: m.DashboardPage,
  }))
);
const InvoicesPage = lazy(() =>
  import("../features/invoices/pages/InvoicesPage").then((m) => ({
    default: m.InvoicesPage,
  }))
);
const ClientsPage = lazy(() =>
  import("../features/clients/pages/ClientsPage").then((m) => ({
    default: m.ClientsPage,
  }))
);
const ReportsPage = lazy(() =>
  import("../features/reports/pages/ReportsPage").then((m) => ({
    default: m.ReportsPage,
  }))
);
const UsersPage = lazy(() =>
  import("../features/users/pages/UsersPage").then((m) => ({ default: m.UsersPage }))
);
const SystemMonitorPage = lazy(() =>
  import("../features/system/pages/SystemMonitorPage").then((m) => ({
    default: m.SystemMonitorPage,
  }))
);

const ROUTE_LABELS = {
  "/login": "Carregando acesso...",
  "/alterar-senha": "Carregando alteração de senha...",
  "/dashboard": "Carregando Dashboard...",
  "/notas-fiscais": "Carregando Notas Fiscais...",
  "/clientes": "Carregando Clientes...",
  "/relatorios": "Carregando Relatórios Fiscais...",
  "/usuarios": "Carregando Usuários...",
  "/monitoramento": "Carregando Monitoramento...",
};

function SuspenseFallback() {
  useEffect(() => {
    loadingTracker.startTask("route-chunk", {
      kind: "route",
      label: "Carregando módulo da página...",
    });
    return () => loadingTracker.finishTask("route-chunk");
  }, []);
  return null;
}

export function AppRoutes() {
  const location = useLocation();
  const isFirstRender = useRef(true);

  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return undefined;
    }
    const taskId = `route-${location.pathname}`;
    loadingTracker.startTask(taskId, {
      kind: "route",
      label: ROUTE_LABELS[location.pathname] || "Carregando página...",
    });
    const raf = requestAnimationFrame(() => {
      loadingTracker.finishTask(taskId);
    });
    return () => {
      cancelAnimationFrame(raf);
      loadingTracker.finishTask(taskId);
    };
  }, [location.pathname]);

  return (
    <Suspense fallback={<SuspenseFallback />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/alterar-senha"
          element={
            <ProtectedRoute allowPasswordChange>
              <ForceChangePasswordPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/notas-fiscais"
          element={
            <ProtectedRoute>
              <InvoicesPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/clientes"
          element={
            <ProtectedRoute>
              <ClientsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/relatorios"
          element={
            <ProtectedRoute>
              <ReportsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/usuarios"
          element={
            <ProtectedRoute>
              <UsersPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/monitoramento"
          element={
            <ProtectedRoute permission="system:monitor">
              <SystemMonitorPage />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
}
