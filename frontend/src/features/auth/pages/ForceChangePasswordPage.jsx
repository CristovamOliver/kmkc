import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { BrandLogo } from "../../../components/ui/BrandLogo";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { useAuth } from "../../../store/AuthContext";

export function ForceChangePasswordPage() {
  const { user, changePassword, logout } = useAuth();
  const navigate = useNavigate();
  const { loading, error, run } = useAsyncAction();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [localError, setLocalError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLocalError("");

    if (newPassword.length < 8) {
      setLocalError("A nova senha deve ter pelo menos 8 caracteres.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setLocalError("A confirmação de senha não confere.");
      return;
    }

    try {
      await run(async () => {
        const updated = await changePassword({ currentPassword, newPassword });
        const target =
          updated?.role?.code === "super_admin" ? "/monitoramento" : "/dashboard";
        navigate(target, { replace: true });
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const displayError = localError || error;

  return (
    <div className="relative min-h-screen flex flex-col items-center justify-center p-gutter-md sm:p-gutter-lg overflow-hidden">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-32 -left-32 w-96 h-96 rounded-full bg-light-primary/10 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-32 -right-32 w-96 h-96 rounded-full bg-light-secondary/10 blur-3xl"
      />

      <main className="relative z-10 w-full max-w-md flex flex-col gap-gutter-lg">
        <section className="rounded-xl bg-light-surface-container-lowest/80 backdrop-blur-2xl border border-light-surface-bright shadow-lg p-gutter-lg sm:p-gutter-xl flex flex-col gap-gutter-lg">
          <header className="flex flex-col items-center text-center gap-gutter-sm">
            <BrandLogo compact />
            <div className="flex flex-col gap-gutter-xs mt-1">
              <h1 className="font-headline text-headline-md text-light-on-surface">
                Alteração obrigatória de senha
              </h1>
              <p className="font-body text-body-md text-light-on-surface-variant">
                Olá, <strong>{user?.full_name || user?.username}</strong>. Por segurança, defina
                uma nova senha antes de acessar o sistema.
              </p>
            </div>
          </header>

          {displayError ? (
            <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 flex items-start gap-gutter-sm">
              <span className="material-symbols-outlined text-[18px] mt-0.5 shrink-0" aria-hidden="true">
                error
              </span>
              <p className="font-body text-body-sm">{displayError}</p>
            </div>
          ) : null}

          <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md">
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-light-on-surface">
                Senha atual
              </span>
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Digite a senha atual"
                autoComplete="current-password"
                className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 px-3.5 py-2.5 text-body-md text-light-on-surface focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
              />
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-light-on-surface">
                Nova senha (mínimo 8 caracteres)
              </span>
              <input
                type="password"
                required
                minLength={8}
                maxLength={128}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Digite a nova senha"
                autoComplete="new-password"
                className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 px-3.5 py-2.5 text-body-md text-light-on-surface focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
              />
            </label>

            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-light-on-surface">
                Confirmar nova senha
              </span>
              <input
                type="password"
                required
                minLength={8}
                maxLength={128}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Repita a nova senha"
                autoComplete="new-password"
                className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 px-3.5 py-2.5 text-body-md text-light-on-surface focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
              />
            </label>

            <div className="flex items-center justify-between gap-3 pt-2">
              <button
                type="button"
                onClick={async () => {
                  await logout();
                  navigate("/login", { replace: true });
                }}
                className="px-4 py-2.5 rounded font-label text-label-md text-light-on-surface-variant hover:bg-light-surface-container-low transition-colors"
              >
                Sair
              </button>
              <button
                type="submit"
                disabled={loading}
                className="flex-1 px-4 py-2.5 rounded font-label text-label-lg bg-light-primary text-light-on-primary hover:opacity-95 disabled:opacity-60 transition-opacity"
              >
                {loading ? "Salvando..." : "Atualizar senha e entrar"}
              </button>
            </div>
          </form>
        </section>
      </main>
    </div>
  );
}
