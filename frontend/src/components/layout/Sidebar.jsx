import { useEffect } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../store/AuthContext";
import { getInitials } from "../../utils/formatters";
import { BrandLogo } from "../ui/BrandLogo";

export function Sidebar({
  mobileOpen,
  onCloseMobile,
  collapsed = false,
  onToggleCollapse,
}) {
  const { user, logout, hasPermission } = useAuth();
  const navigate = useNavigate();

  const canManageUsers = hasPermission("users:manage");

  const navItems = [
    { to: "/dashboard", icon: "dashboard", label: "Dashboard", visible: true },
    { to: "/notas-fiscais", icon: "description", label: "Notas Fiscais", visible: true },
    { to: "/clientes", icon: "business", label: "Clientes", visible: true },
    { to: "/relatorios", icon: "assessment", label: "Relatórios", visible: true },
    {
      to: "/usuarios",
      icon: canManageUsers ? "group" : "person",
      label: canManageUsers ? "Usuários" : "Usuário",
      visible: true,
    },
    {
      to: "/monitoramento",
      icon: "monitoring",
      label: "Monitoramento",
      visible: hasPermission("system:monitor"),
    },
  ].filter((item) => item.visible);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onCloseMobile?.();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen, onCloseMobile]);

  const renderNavLinks = (isCompact = false) => (
    <nav aria-label="Menu principal" className="flex flex-col gap-gutter-xs">
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={onCloseMobile}
          title={isCompact ? item.label : undefined}
          aria-label={isCompact ? item.label : undefined}
          className={({ isActive }) =>
            `flex items-center ${isCompact ? "justify-center px-1.5" : "gap-2.5 px-2.5"} py-2.5 rounded transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary ${
              isActive
                ? "bg-gradient-to-r from-[#DCE7F7] via-[#E8EFFB] to-[#F7E6E6]/75 text-[#223A57] border border-[#98B9E8]/60 border-l-4 border-l-[#B65B5B] shadow-sm dark:from-[#1A3863] dark:via-[#162F54] dark:to-[#3D1B27]/85 dark:text-[#EAF1FB] dark:border-[#4A7EC7]/55 dark:border-l-[#E05252]"
                : "text-light-on-surface-variant hover:bg-[#EAF0F9]/80 hover:text-light-primary dark:hover:bg-[#162F54]/80 dark:hover:text-[#EAF1FB]"
            }`
          }
        >
          <span className="material-symbols-outlined text-[20px] shrink-0" aria-hidden="true">
            {item.icon}
          </span>
          {!isCompact ? <span className="font-label text-label-lg truncate">{item.label}</span> : null}
        </NavLink>
      ))}
    </nav>
  );

  return (
    <>
      <aside
        className={`hidden lg:flex lg:flex-col shrink-0 min-h-screen bg-light-surface-container-lowest/75 backdrop-blur-xl border-r border-light-surface-bright shadow-sm justify-between relative z-20 transition-[width] duration-surface-enter ease-out ${
          collapsed ? "w-16 p-2.5" : "w-48 p-3"
        }`}
      >
        <div className="flex flex-col gap-gutter-lg">
          <div
            className={`flex ${
              collapsed ? "flex-col items-center gap-2" : "items-start justify-between gap-1"
            } px-1 py-1`}
          >
            <div className={collapsed ? "" : "flex-1 flex justify-center"}>
              <Link
                to="/dashboard"
                aria-label="Ir para o Dashboard"
                title="Ir para o Dashboard"
                className="inline-flex rounded transition-opacity duration-state-change hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
              >
                <BrandLogo compact={!collapsed} mini={collapsed} />
              </Link>
            </div>
            {onToggleCollapse ? (
              <button
                type="button"
                onClick={onToggleCollapse}
                aria-label={collapsed ? "Expandir menu" : "Recolher menu"}
                aria-expanded={!collapsed}
                title={collapsed ? "Expandir menu" : "Recolher menu"}
                className="inline-flex items-center justify-center w-7 h-7 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary shrink-0"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  {collapsed ? "chevron_right" : "chevron_left"}
                </span>
              </button>
            ) : null}
          </div>
          {renderNavLinks(collapsed)}
        </div>

        <div className="pt-gutter-md border-t border-light-outline-variant/30 flex flex-col gap-gutter-sm">
          <div
            className={`flex items-center ${
              collapsed ? "justify-center" : "gap-gutter-sm px-2"
            } py-1.5`}
            title={collapsed ? `${user?.full_name || ""} (${user?.role?.name || ""})` : undefined}
          >
            <div className="w-9 h-9 rounded-full bg-light-primary-container text-light-on-primary flex items-center justify-center shrink-0">
              <span className="font-label text-label-md">{getInitials(user?.full_name)}</span>
            </div>
            {!collapsed ? (
              <div className="flex flex-col min-w-0">
                <span className="font-label text-label-lg text-light-on-surface truncate">
                  {user?.full_name}
                </span>
                <span className="font-body text-body-sm text-light-on-surface-variant truncate">
                  {user?.role?.name}
                </span>
              </div>
            ) : null}
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title={collapsed ? "Sair do sistema" : undefined}
            aria-label={collapsed ? "Sair do sistema" : undefined}
            className={`flex items-center ${
              collapsed ? "justify-center px-1.5" : "gap-2.5 px-2.5"
            } py-2 rounded text-light-on-surface-variant hover:bg-light-secondary-container/60 hover:text-light-secondary transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary`}
          >
            <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
              logout
            </span>
            {!collapsed ? <span className="font-label text-label-md">Sair do sistema</span> : null}
          </button>
        </div>
      </aside>

      {mobileOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Menu de navegação"
          className="fixed inset-0 z-50 lg:hidden flex bg-black/35 backdrop-blur-sm"
        >
          <div className="w-72 h-full bg-light-surface-container-lowest/95 backdrop-blur-2xl border-r border-light-surface-bright shadow-xl flex flex-col justify-between">
            <div>
              <header className="flex items-center justify-between px-5 py-4 border-b border-light-outline-variant/40">
                <Link
                  to="/dashboard"
                  onClick={onCloseMobile}
                  aria-label="Ir para o Dashboard"
                  className="font-headline text-title-lg text-light-on-surface rounded transition-colors duration-state-change hover:text-light-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
                >
                  KMKC Notas
                </Link>
                <button
                  type="button"
                  onClick={onCloseMobile}
                  aria-label="Fechar menu"
                  className="inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
                >
                  <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </header>
              <div className="p-4">{renderNavLinks(false)}</div>
            </div>
            <div className="p-4 border-t border-light-outline-variant/30">
              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center gap-gutter-sm px-3 py-2.5 rounded text-light-secondary hover:bg-light-secondary-container/50"
              >
                <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                  logout
                </span>
                <span className="font-label text-label-lg">Sair do sistema</span>
              </button>
            </div>
          </div>
          <div className="flex-1" onClick={onCloseMobile} />
        </div>
      ) : null}
    </>
  );
}
