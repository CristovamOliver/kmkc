import { Navigate } from "react-router-dom";
import { useAuth } from "../store/AuthContext";

export function ProtectedRoute({ children, permission, allowPasswordChange = false }) {
  const { user, isAuthenticated, loading, hasPermission } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center font-body text-body-md text-light-on-surface-variant">
        Carregando portal KMKC Notas...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (user?.must_change_password && !allowPasswordChange) {
    return <Navigate to="/alterar-senha" replace />;
  }

  if (!user?.must_change_password && allowPasswordChange) {
    return <Navigate to="/dashboard" replace />;
  }

  if (permission && !hasPermission(permission)) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}
