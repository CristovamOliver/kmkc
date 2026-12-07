import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { BrandLogo } from "../../../components/ui/BrandLogo";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { authService } from "../../../services/authService";
import { useAuth } from "../../../store/AuthContext";

export function LoginPage() {
  const { isAuthenticated, login } = useAuth();
  const navigate = useNavigate();
  const { loading, error, setError, run } = useAsyncAction();

  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);

  const [recoveryEmail, setRecoveryEmail] = useState("");
  const [recoveryMessage, setRecoveryMessage] = useState("");

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    await run(async () => {
      await login({ email, password, rememberMe });
      navigate("/dashboard", { replace: true });
    });
  };

  const handleRecoverySubmit = async (e) => {
    e.preventDefault();
    setRecoveryMessage("");
    await run(async () => {
      const res = await authService.forgotPassword(recoveryEmail);
      setRecoveryMessage(res.message);
    });
  };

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
            <BrandLogo />
            <div className="flex flex-col gap-gutter-xs mt-1">
              <h1 className="font-headline text-headline-lg text-light-on-surface">
                {mode === "login" ? "KMKC Notas" : "Recuperar acesso"}
              </h1>
              <p className="font-body text-body-md text-light-on-surface-variant">
                {mode === "login"
                  ? "Portal corporativo para controle de notas fiscais."
                  : "Informe seu e-mail corporativo para redefinir a senha."}
              </p>
            </div>
          </header>

          {error ? (
            <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 flex items-start gap-gutter-sm">
              <span className="material-symbols-outlined text-[18px] mt-0.5 shrink-0" aria-hidden="true">
                error
              </span>
              <p className="font-body text-body-sm">{error}</p>
            </div>
          ) : null}

          {mode === "login" ? (
            <form onSubmit={handleLoginSubmit} className="flex flex-col gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-light-on-surface">
                  E-mail corporativo
                </span>
                <div className="relative flex items-center">
                  <span
                    aria-hidden="true"
                    className="material-symbols-outlined text-[18px] text-light-on-surface-variant absolute left-3.5 pointer-events-none"
                  >
                    mail
                  </span>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="nome@kmkctransportes.com.br"
                    inputMode="email"
                    className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 pl-10 pr-3.5 py-2.5 text-body-md text-light-on-surface placeholder:text-light-on-surface-variant/60 focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
                  />
                </div>
              </label>

              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-light-on-surface">Senha</span>
                <div className="relative flex items-center">
                  <span
                    aria-hidden="true"
                    className="material-symbols-outlined text-[18px] text-light-on-surface-variant absolute left-3.5 pointer-events-none"
                  >
                    lock
                  </span>
                  <input
                    type={showPassword ? "text" : "password"}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Digite sua senha"
                    autoComplete="current-password"
                    className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 pl-10 pr-10 py-2.5 text-body-md text-light-on-surface placeholder:text-light-on-surface-variant/60 focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label="Mostrar ou ocultar senha"
                    className="absolute right-2.5 inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low"
                  >
                    <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                      {showPassword ? "visibility_off" : "visibility"}
                    </span>
                  </button>
                </div>
              </label>

              <div className="flex items-center justify-between gap-gutter-sm">
                <label className="inline-flex items-center gap-gutter-sm cursor-pointer">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
                  />
                  <span className="font-body text-body-sm text-light-on-surface-variant">
                    Manter conectado
                  </span>
                </label>
                <button
                  type="button"
                  onClick={() => {
                    setError("");
                    setRecoveryEmail(email);
                    setMode("recovery");
                  }}
                  className="font-label text-label-md text-light-primary hover:underline"
                >
                  Esqueci minha senha
                </button>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-gutter-sm px-5 py-3 rounded bg-light-primary text-light-on-primary shadow-sm hover:bg-light-primary-container transition-colors duration-state-change disabled:opacity-60"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  login
                </span>
                <span className="font-label text-label-lg">
                  {loading ? "Entrando..." : "Entrar no sistema"}
                </span>
              </button>
            </form>
          ) : (
            <form onSubmit={handleRecoverySubmit} className="flex flex-col gap-gutter-md">
              <label className="flex flex-col gap-gutter-xs">
                <span className="font-label text-label-md text-light-on-surface">
                  E-mail cadastrado
                </span>
                <div className="relative flex items-center">
                  <span
                    aria-hidden="true"
                    className="material-symbols-outlined text-[18px] text-light-on-surface-variant absolute left-3.5 pointer-events-none"
                  >
                    mail
                  </span>
                  <input
                    type="email"
                    required
                    value={recoveryEmail}
                    onChange={(e) => setRecoveryEmail(e.target.value)}
                    placeholder="nome@kmkctransportes.com.br"
                    inputMode="email"
                    className="w-full rounded bg-light-surface-container-lowest/90 border border-light-outline-variant/70 pl-10 pr-3.5 py-2.5 text-body-md text-light-on-surface placeholder:text-light-on-surface-variant/60 focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
                  />
                </div>
                <span className="font-body text-body-sm text-light-on-surface-variant">
                  Enviaremos instruções para redefinir sua senha.
                </span>
              </label>

              {recoveryMessage ? (
                <div className="rounded bg-success-container text-on-success-container px-4 py-3 flex items-start gap-gutter-sm">
                  <span className="material-symbols-outlined text-[18px] mt-0.5 shrink-0" aria-hidden="true">
                    check_circle
                  </span>
                  <p className="font-body text-body-sm">{recoveryMessage}</p>
                </div>
              ) : null}

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-gutter-sm px-5 py-3 rounded bg-light-primary text-light-on-primary shadow-sm hover:bg-light-primary-container transition-colors duration-state-change disabled:opacity-60"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  send
                </span>
                <span className="font-label text-label-lg">
                  {loading ? "Enviando..." : "Enviar instruções"}
                </span>
              </button>

              <button
                type="button"
                onClick={() => {
                  setError("");
                  setRecoveryMessage("");
                  setMode("login");
                }}
                className="w-full inline-flex items-center justify-center gap-gutter-xs py-2 font-label text-label-md text-light-on-surface-variant hover:text-light-on-surface"
              >
                <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                  arrow_back
                </span>
                <span>Voltar para o login</span>
              </button>
            </form>
          )}

          <footer className="pt-gutter-md border-t border-light-outline-variant/30 flex items-center justify-center gap-gutter-xs text-light-on-surface-variant">
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              verified_user
            </span>
            <span className="font-body text-body-sm">Acesso restrito a colaboradores KMKC</span>
          </footer>
        </section>
      </main>
    </div>
  );
}
