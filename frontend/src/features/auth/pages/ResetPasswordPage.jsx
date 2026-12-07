import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { BrandLogo } from "../../../components/ui/BrandLogo";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { authService } from "../../../services/authService";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const initialToken = searchParams.get("token") || "";
  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const { loading, error, run } = useAsyncAction();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSuccessMsg("");
    await run(async () => {
      const res = await authService.resetPassword({ token, newPassword });
      setSuccessMsg(res.message);
    });
  };

  return (
    <div className="relative min-h-screen flex flex-col items-center justify-center p-gutter-md">
      <main className="w-full max-w-md rounded-xl bg-light-surface-container-lowest/80 backdrop-blur-2xl border border-light-surface-bright shadow-lg p-gutter-lg sm:p-gutter-xl flex flex-col gap-gutter-lg">
        <header className="flex flex-col items-center text-center gap-gutter-sm">
          <BrandLogo />
          <h1 className="font-headline text-headline-lg text-light-on-surface">
            Redefinir senha
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Defina uma nova senha com pelo menos 8 caracteres.
          </p>
        </header>

        {error ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {error}
          </div>
        ) : null}

        {successMsg ? (
          <div className="rounded bg-success-container text-on-success-container px-4 py-3 font-body text-body-sm">
            {successMsg}
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="flex flex-col gap-gutter-md">
          {!initialToken ? (
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-light-on-surface">
                Token de recuperação
              </span>
              <input
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 px-3.5 py-2.5 text-body-md focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
              />
            </label>
          ) : null}

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Nova senha</span>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Mínimo de 8 caracteres"
              className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 px-3.5 py-2.5 text-body-md"
            />
          </label>

          <button
            type="submit"
            disabled={loading}
            className="w-full px-5 py-3 rounded bg-light-primary text-light-on-primary font-label text-label-lg hover:bg-light-primary-container"
          >
            {loading ? "Salvando..." : "Salvar nova senha"}
          </button>
        </form>

        <Link
          to="/login"
          className="text-center font-label text-label-md text-light-primary hover:underline"
        >
          Voltar para o login
        </Link>
      </main>
    </div>
  );
}
