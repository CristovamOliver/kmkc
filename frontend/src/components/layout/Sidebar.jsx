import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../store/AuthContext";
import { getInitials } from "../../utils/formatters";
import { BrandLogo } from "../ui/BrandLogo";

export function Sidebar({ mobileOpen, onCloseMobile }) {
  const { user, logout, hasPermission } = useAuth();
  const navigate = useNavigate();

  const navItems = [
    { to: "/dashboard", icon: "dashboard", label: "Dashboard", visible: true },
    { to: "/notas-fiscais", icon: "description", label: "Notas Fiscais", visible: true },
    { to: "/relatorios", icon: "assessment", label: "Relatórios", visible: true },
    {
      to: "/usuarios",
      icon: "group",
      label: "Usuários",
      visible: hasPermission("users:manage"),
    },
  ].filter((item) => item.visible);

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const navLinks = (
    <nav aria-label="Menu principal" className="flex flex-col gap-gutter-xs">
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={onCloseMobile}
          className={({ isActive }) =>
            `flex items-center gap-gutter-sm px-3 py-2.5 rounded transition-colors duration-state-change ${
              isActive
                ? "bg-light-primary text-light-on-primary shadow-sm"
                : "text-light-on-surface-variant hover:bg-light-surface-container-low/80 hover:text-light-on-surface"
            }`
          }
        >
          <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
            {item.icon}
          </span>
          <span className="font-label text-label-lg">{item.label}</span>
        </NavLink>
      ))}
    </nav>
  );

  return (
    <>
      <aside className="hidden lg:flex lg:flex-col w-64 shrink-0 min-h-screen bg-light-surface-container-lowest/75 backdrop-blur-xl border-r border-light-surface-bright shadow-sm p-gutter-md justify-between relative z-20">
        <div className="flex flex-col gap-gutter-lg">
          <div className="flex items-center gap-gutter-sm px-2 py-1">
            <BrandLogo compact />
            <div className="flex flex-col">
              <span className="font-headline text-title-md text-light-on-surface">KMKC Notas</span>
              <span className="font-body text-label-md text-light-on-surface-variant">
                Controle Fiscal
              </span>
            </div>
          </div>
          {navLinks}
        </div>

        <div className="pt-gutter-md border-t border-light-outline-variant/30 flex flex-col gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm px-2 py-1.5">
            <div className="w-9 h-9 rounded-full bg-light-primary-container text-light-on-primary flex items-center justify-center shrink-0">
              <span className="font-label text-label-md">{getInitials(user?.full_name)}</span>
            </div>
            <div className="flex flex-col min-w-0">
              <span className="font-label text-label-lg text-light-on-surface truncate">
                {user?.full_name}
              </span>
              <span className="font-body text-body-sm text-light-on-surface-variant truncate">
                {user?.role?.name}
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex items-center gap-gutter-sm px-3 py-2 rounded text-light-on-surface-variant hover:bg-light-secondary-container/60 hover:text-light-secondary transition-colors duration-state-change"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              logout
            </span>
            <span className="font-label text-label-md">Sair do sistema</span>
          </button>
        </div>
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden flex bg-black/35 backdrop-blur-sm">
          <div className="w-72 h-full bg-light-surface-container-lowest/95 backdrop-blur-2xl border-r border-light-surface-bright shadow-xl flex flex-col justify-between">
            <div>
              <header className="flex items-center justify-between px-5 py-4 border-b border-light-outline-variant/40">
                <h2 className="font-headline text-title-lg text-light-on-surface">KMKC Notas</h2>
                <button
                  type="button"
                  onClick={onCloseMobile}
                  aria-label="Fechar menu"
                  className="inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low"
                >
                  <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                    close
                  </span>
                </button>
              </header>
              <div className="p-4">{navLinks}</div>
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
