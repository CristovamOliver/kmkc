import { useEffect, useState } from "react";
import { useRegisterSW } from "virtual:pwa-register/react";

const INSTALL_DISMISSED_KEY = "kmkc_pwa_install_dismissed";

export function PwaPrompts() {
  const [deferredPrompt, setDeferredPrompt] = useState(null);
  const [installDismissed, setInstallDismissed] = useState(
    () => sessionStorage.getItem(INSTALL_DISMISSED_KEY) === "true"
  );
  const [isOffline, setIsOffline] = useState(() =>
    typeof navigator !== "undefined" ? !navigator.onLine : false
  );

  const {
    needRefresh: [needRefresh, setNeedRefresh],
    updateServiceWorker,
  } = useRegisterSW();

  useEffect(() => {
    const handleBeforeInstall = (event) => {
      event.preventDefault();
      setDeferredPrompt(event);
    };
    const handleAppInstalled = () => {
      setDeferredPrompt(null);
    };
    const handleOnline = () => setIsOffline(false);
    const handleOffline = () => setIsOffline(true);

    window.addEventListener("beforeinstallprompt", handleBeforeInstall);
    window.addEventListener("appinstalled", handleAppInstalled);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    return () => {
      window.removeEventListener("beforeinstallprompt", handleBeforeInstall);
      window.removeEventListener("appinstalled", handleAppInstalled);
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  const handleInstall = async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    if (outcome === "accepted") {
      setDeferredPrompt(null);
    } else {
      sessionStorage.setItem(INSTALL_DISMISSED_KEY, "true");
      setInstallDismissed(true);
    }
  };

  const handleDismissInstall = () => {
    sessionStorage.setItem(INSTALL_DISMISSED_KEY, "true");
    setInstallDismissed(true);
  };

  const showInstall = Boolean(deferredPrompt) && !installDismissed;

  if (!isOffline && !needRefresh && !showInstall) return null;

  return (
    <aside
      aria-label="Notificações do aplicativo"
      className="fixed bottom-4 left-4 z-40 w-[calc(100vw-2rem)] max-w-sm flex flex-col gap-2.5 pointer-events-none"
    >
      {isOffline && (
        <div
          role="status"
          aria-live="polite"
          className="pointer-events-auto rounded-lg bg-warning-container/95 backdrop-blur-2xl border border-warning/30 shadow-xl px-3.5 py-2.5 flex items-center gap-2.5 text-on-warning-container"
        >
          <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
            wifi_off
          </span>
          <p className="font-body text-body-sm">
            Você está offline. Algumas ações exigem conexão.
          </p>
        </div>
      )}

      {needRefresh && (
        <div
          role="status"
          aria-live="polite"
          className="pointer-events-auto rounded-lg bg-light-surface-container-lowest/95 backdrop-blur-2xl border border-light-surface-bright shadow-xl p-3.5 flex flex-col gap-2.5 text-light-on-surface"
        >
          <div className="flex items-start gap-2.5">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-full shrink-0 bg-light-primary-container/15 text-light-primary">
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                system_update
              </span>
            </span>
            <div className="min-w-0 flex-1">
              <p className="font-label text-label-md text-light-on-surface">
                Nova versão disponível
              </p>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                Atualize para aplicar as melhorias mais recentes do portal.
              </p>
            </div>
          </div>
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setNeedRefresh(false)}
              className="px-3 py-1.5 rounded-sm font-label text-label-md text-light-on-surface-variant hover:bg-light-surface-container-low transition-colors"
            >
              Depois
            </button>
            <button
              type="button"
              onClick={() => updateServiceWorker(true)}
              className="px-3 py-1.5 rounded-sm font-label text-label-md bg-light-primary text-light-on-primary hover:opacity-90 transition-opacity"
            >
              Atualizar
            </button>
          </div>
        </div>
      )}

      {showInstall && (
        <div
          role="region"
          aria-label="Instalar aplicativo"
          className="pointer-events-auto rounded-lg bg-light-surface-container-lowest/95 backdrop-blur-2xl border border-light-surface-bright shadow-xl p-3.5 flex flex-col gap-2.5 text-light-on-surface"
        >
          <div className="flex items-start gap-2.5">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-full shrink-0 bg-light-primary-container/15 text-light-primary">
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                install_desktop
              </span>
            </span>
            <div className="min-w-0 flex-1">
              <p className="font-label text-label-md text-light-on-surface">
                Instalar KMKC Notas
              </p>
              <p className="font-body text-body-sm text-light-on-surface-variant">
                Acesse o portal fiscal como aplicativo no seu computador ou celular.
              </p>
            </div>
          </div>
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={handleDismissInstall}
              className="px-3 py-1.5 rounded-sm font-label text-label-md text-light-on-surface-variant hover:bg-light-surface-container-low transition-colors"
            >
              Agora não
            </button>
            <button
              type="button"
              onClick={handleInstall}
              className="px-3 py-1.5 rounded-sm font-label text-label-md bg-light-primary text-light-on-primary hover:opacity-90 transition-opacity"
            >
              Instalar
            </button>
          </div>
        </div>
      )}
    </aside>
  );
}
