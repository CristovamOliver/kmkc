import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { usersService } from "../../../services/usersService";

export function DeactivateUserModal({ targetUser, onClose, onDeactivated }) {
  const { loading, error, run } = useAsyncAction();

  const handleConfirm = async () => {
    if (!targetUser) return;
    await run(async () => {
      await usersService.deactivateUser(targetUser.id);
      onDeactivated?.();
      onClose();
    });
  };

  return (
    <Modal
      open={Boolean(targetUser)}
      onClose={onClose}
      maxWidth="max-w-md"
      title="Desativar usuário?"
    >
      <div className="px-6 py-4 flex flex-col gap-3">
        {error ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {error}
          </div>
        ) : null}
        <p className="font-body text-body-md text-light-on-surface-variant">
          O colaborador <strong>{targetUser?.full_name}</strong> perderá acesso imediato ao portal,
          mantendo todo o histórico de notas fiscais registradas.
        </p>
      </div>
      <footer className="flex items-center justify-end gap-gutter-sm px-6 py-4 bg-light-surface-container-low/50 border-t border-light-outline-variant/40">
        <Button variant="secondary" onClick={onClose}>
          Manter ativo
        </Button>
        <Button variant="danger" disabled={loading} onClick={handleConfirm}>
          {loading ? "Desativando..." : "Desativar"}
        </Button>
      </footer>
    </Modal>
  );
}
