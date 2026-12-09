import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { notificationsService } from "../../services/notificationsService";
import { useTheme } from "../../store/ThemeContext";
import { formatDateTimeBR } from "../../utils/formatters";

export function Topbar({
  onOpenMobileMenu,
  searchQuery,
  onSearchChange,
  onSearchSubmit = null,
  showSearch = true,
}) {
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const [notifOpen, setNotifOpen] = useState(false);
  const [feed, setFeed] = useState({ unread_count: 0, items: [] });
  const notifContainerRef = useRef(null);

  const loadNotifications = async () => {
    try {
      const data = await notificationsService.list(10);
      setFeed(data);
    } catch {
      // Ignore background poll failures silently
    }
  };

  useEffect(() => {
    loadNotifications();
    const onRefresh = () => loadNotifications();
    window.addEventListener("kmkc:notifications-refresh", onRefresh);
    return () => window.removeEventListener("kmkc:notifications-refresh", onRefresh);
  }, []);

  useEffect(() => {
    if (!notifOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") setNotifOpen(false);
    };
    const onMouseDown = (e) => {
      if (notifContainerRef.current && !notifContainerRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("mousedown", onMouseDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("mousedown", onMouseDown);
    };
  }, [notifOpen]);

  const handleSubmitSearch = (e) => {
    e.preventDefault();
    if (onSearchSubmit) {
      onSearchSubmit(searchQuery?.trim() || "");
      return;
    }
    if (searchQuery?.trim()) {
      navigate(`/notas-fiscais?search=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationsService.markAllRead();
      await loadNotifications();
    } catch {
      // Ignore transient notification errors without breaking the UI
    }
  };

  const handleMarkOneRead = async (id) => {
    try {
      await notificationsService.markRead(id);
      await loadNotifications();
    } catch {
      // Ignore transient notification errors without breaking the UI
    }
  };

  return (
    <header className="sticky top-0 z-20 flex items-center justify-between gap-gutter-md px-gutter-md sm:px-gutter-lg py-gutter-md bg-light-surface-container-lowest/65 backdrop-blur-xl border-b border-light-surface-bright/80">
      <div className="flex items-center gap-gutter-sm flex-1 max-w-md">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Abrir menu"
          className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded bg-light-surface-container-lowest/80 border border-light-outline-variant/50 text-light-on-surface shrink-0"
        >
          <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
            menu
          </span>
        </button>
        {showSearch ? (
          <form onSubmit={handleSubmitSearch} className="relative flex items-center w-full">
            <span
              aria-hidden="true"
              className="material-symbols-outlined text-[18px] text-light-on-surface-variant absolute left-3 pointer-events-none"
            >
              search
            </span>
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              aria-label="Buscar notas fiscais"
              placeholder="Nome / Razão social ou CNPJ"
              className="w-full rounded bg-light-surface-container-lowest/80 border border-light-outline-variant/50 pl-9 pr-3 py-2 text-body-sm text-light-on-surface placeholder:text-light-on-surface-variant/70 focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
            />
          </form>
        ) : null}
      </div>

      <div ref={notifContainerRef} className="relative flex items-center gap-gutter-sm">
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Ativar tema claro" : "Ativar tema escuro"}
          title={theme === "dark" ? "Alternar para tema claro" : "Alternar para tema escuro"}
          className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-light-surface-container-lowest/80 border border-light-outline-variant/50 text-light-on-surface-variant hover:text-light-on-surface transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
        >
          <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
            {theme === "dark" ? "light_mode" : "dark_mode"}
          </span>
        </button>
        <button
          type="button"
          aria-label="Notificações"
          aria-expanded={notifOpen}
          aria-haspopup="true"
          onClick={() => {
            setNotifOpen((prev) => !prev);
            if (!notifOpen) loadNotifications();
          }}
          className="relative inline-flex items-center justify-center w-9 h-9 rounded-full bg-light-surface-container-lowest/80 border border-light-outline-variant/50 text-light-on-surface-variant hover:text-light-on-surface transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary"
        >
          <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
            notifications
          </span>
          {feed.unread_count > 0 ? (
            <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-light-secondary text-light-on-secondary text-[10px] font-bold flex items-center justify-center tabular-nums">
              {feed.unread_count}
            </span>
          ) : null}
        </button>

        {notifOpen ? (
          <div className="absolute right-0 top-11 w-80 sm:w-96 rounded-md bg-light-surface-container-lowest/95 backdrop-blur-2xl border border-light-surface-bright shadow-xl p-4 flex flex-col gap-3 z-40">
            <div className="flex items-center justify-between border-b border-light-outline-variant/30 pb-2">
              <span className="font-headline text-title-md text-light-on-surface">Notificações</span>
              {feed.unread_count > 0 ? (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  className="font-label text-label-md text-light-primary hover:underline"
                >
                  Marcar todas como lidas
                </button>
              ) : null}
            </div>
            <div className="max-h-72 overflow-y-auto flex flex-col gap-2">
              {feed.items.length === 0 ? (
                <p className="font-body text-body-sm text-light-on-surface-variant py-4 text-center">
                  Nenhuma notificação registrada.
                </p>
              ) : (
                feed.items.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleMarkOneRead(item.id)}
                    className={`text-left rounded p-2.5 border transition-colors ${
                      item.is_read
                        ? "bg-light-surface-container-lowest/60 border-light-outline-variant/20"
                        : "bg-light-surface-container-low/70 border-light-primary/20"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-label text-label-md text-light-on-surface">
                        {item.title}
                      </span>
                      {!item.is_read ? (
                        <span className="w-2 h-2 rounded-full bg-light-secondary shrink-0">
                          <span className="sr-only">Não lida</span>
                        </span>
                      ) : null}
                    </div>
                    <p className="font-body text-body-sm text-light-on-surface-variant mt-0.5">
                      {item.message}
                    </p>
                    <span className="font-body text-[11px] text-light-on-surface-variant/80 mt-1 block tabular-nums">
                      {formatDateTimeBR(item.created_at)}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        ) : null}
      </div>
    </header>
  );
}
