import { useState } from "react";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

const SIDEBAR_STORAGE_KEY = "kmkc_sidebar_collapsed";

export function AppShell({
  children,
  searchQuery = "",
  onSearchChange = () => {},
  onSearchSubmit = null,
  showSearch = true,
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true"
  );

  const handleToggleCollapse = () => {
    setCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      return next;
    });
  };

  return (
    <div className="relative min-h-screen flex flex-col lg:flex-row">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed -top-40 -left-20 w-96 h-96 rounded-full bg-light-primary/10 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none fixed bottom-0 right-0 w-96 h-96 rounded-full bg-light-secondary/10 blur-3xl"
      />

      <Sidebar
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        collapsed={collapsed}
        onToggleCollapse={handleToggleCollapse}
      />

      <div className="flex-1 flex flex-col min-w-0 relative z-10">
        <Topbar
          onOpenMobileMenu={() => setMobileOpen(true)}
          searchQuery={searchQuery}
          onSearchChange={onSearchChange}
          onSearchSubmit={onSearchSubmit}
          showSearch={showSearch}
        />
        <main className="flex-1 p-gutter-md sm:p-gutter-lg flex flex-col gap-gutter-lg max-w-[1480px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
