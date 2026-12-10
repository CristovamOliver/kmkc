import { useEffect, useRef, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { useAuth } from "../../../store/AuthContext";

export function ChangePasswordModal({ open, onClose }) {
  const { changePassword } = useAuth();
  const { loading, error, setError, run } = useAsyncAction();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showCurrent, setShowCurrent] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [localError, setLocalError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const closeTimerRef = useRef(null);

  useEffect(() => {
    if (closeTimerRef.current) {
      clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
    if (!open) return;
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
    setShowCurrent(false);
    setShowNew(false);
    setShowConfirm(false);
    setLocalError("");
    setSuccessMessage("");
    setError("");
  }, [open, setError]);

  useEffect(() => {
    return () => {
      if (closeTimerRef.current) clearTimeout(closeTimerRef.current);
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLocalError("");
    setSuccessMessage("");
    setError("");

    if (newPassword.length < 8) {
      setLocalError("A nova senha deve ter pelo menos 8 caracteres.");
      return;
    }
    if (newPassword === currentPassword) {
      setLocalError("A nova senha deve ser diferente da senha atual.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setLocalError("A confirmação da nova senha não confere.");
      return;
    }

    try {
      await run(async () => {
        await changePassword({ currentPassword, newPassword });
        setCurrentPassword("");
        setNewPassword("");
        setConfirmPassword("");
        setSuccessMessage("Senha alterada com sucesso.");
        closeTimerRef.current = setTimeout(() => {
          onClose();
        }, 1200);
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  const displayError = localError || error;

  return (
    <Modal
      open={open}
      onClose={onClose}
      maxWidth="max-w-lg"
      title="Alterar minha senha"
      subtitle="Atualize sua senha de acesso ao portal KMKC Notas."
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {displayError ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 flex items-start gap-gutter-sm">
            <span
              className="material-symbols-outlined text-[18px] mt-0.5 shrink-0"
              aria-hidden="true"
            >
              error
            </span>
            <p className="font-body text-body-sm">{displayError}</p>
          </div>
        ) : null}

        {successMessage ? (
          <div className="rounded bg-success-container text-on-success-container px-4 py-3 flex items-start gap-gutter-sm">
            <span
              className="material-symbols-outlined text-[18px] mt-0.5 shrink-0"
              aria-hidden="true"
            >
              check_circle
            </span>
            <p className="font-body text-body-sm">{successMessage}</p>
          </div>
        ) : null}

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">Senha atual</span>
          <div className="relative flex items-center">
            <input
              type={showCurrent ? "text" : "password"}
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Digite sua senha atual"
              autoComplete="current-password"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 pl-3 pr-10 py-2 text-body-md text-light-on-surface focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => setShowCurrent((prev) => !prev)}
              aria-label="Mostrar ou ocultar senha atual"
              className="absolute right-2 inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {showCurrent ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            Nova senha (mínimo 8 caracteres)
          </span>
          <div className="relative flex items-center">
            <input
              type={showNew ? "text" : "password"}
              required
              minLength={8}
              maxLength={128}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Digite a nova senha"
              autoComplete="new-password"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 pl-3 pr-10 py-2 text-body-md text-light-on-surface focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => setShowNew((prev) => !prev)}
              aria-label="Mostrar ou ocultar nova senha"
              className="absolute right-2 inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {showNew ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
        </label>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            Confirmar nova senha
          </span>
          <div className="relative flex items-center">
            <input
              type={showConfirm ? "text" : "password"}
              required
              minLength={8}
              maxLength={128}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Repita a nova senha"
              autoComplete="new-password"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 pl-3 pr-10 py-2 text-body-md text-light-on-surface focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => setShowConfirm((prev) => !prev)}
              aria-label="Mostrar ou ocultar confirmação da nova senha"
              className="absolute right-2 inline-flex items-center justify-center w-8 h-8 rounded-full text-light-on-surface-variant hover:bg-light-surface-container-low"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {showConfirm ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
        </label>

        <footer className="flex items-center justify-end gap-gutter-sm pt-4 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" type="submit" disabled={loading || Boolean(successMessage)}>
            {loading ? "Salvando..." : "Salvar nova senha"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
