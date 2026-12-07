import { Suspense, lazy, useEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { loadingTracker } from "../store/loadingTracker";
import { ProtectedRoute } from "./ProtectedRoute";

const LoginPage = lazy(() =>
  import("../features/auth/pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const ResetPasswordPage = lazy(() =>
  import("../features/auth/pages/ResetPasswordPage").then((m) => ({
    default: m.ResetPasswordPage,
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
const ReportsPage = lazy(() =>
  import("../features/reports/pages/ReportsPage").then((m) => ({
    default: m.ReportsPage,
  }))
);
const UsersPage = lazy(() =>
  import("../features/users/pages/UsersPage").then((m) => ({ default: m.UsersPage }))
);

const ROUTE_LABELS = {
  "/login": "Carregando acesso...",
  "/redefinir-senha": "Carregando redefinição de senha...",
  "/dashboard": "Carregando Dashboard...",
  "/notas-fiscais": "Carregando Notas Fiscais...",
  "/relatorios": "Carregando Relatórios Fiscais...",
  "/usuarios": "Carregando Usuários...",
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
        <Route path="/redefinir-senha" element={<ResetPasswordPage />} />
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
            <ProtectedRoute permission="users:manage">
              <UsersPage />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  );
}
