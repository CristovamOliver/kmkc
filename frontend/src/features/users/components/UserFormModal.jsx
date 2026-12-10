import { useEffect, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { usersService } from "../../../services/usersService";
import { useAuth } from "../../../store/AuthContext";

const USERNAME_REGEX = /^[A-Za-z]{2,20}$/;
const USERNAME_RULE_TEXT =
  "2 a 20 caracteres. Apenas letras de A a Z, sem espaços, números, acentos ou caracteres especiais.";
const HIDDEN_PERMISSION_CODES = new Set(["invoices:cancel"]);
const ADMIN_ONLY_PERMISSION_CODES = new Set(["users:manage"]);

export function UserFormModal({ open, editingUser, metadata, onClose, onSaved }) {
  const { user: currentUser } = useAuth();
  const { loading, error, setError, run } = useAsyncAction();
  const isEditing = Boolean(editingUser);
  const isEditingSelf = Boolean(editingUser && currentUser && editingUser.id === currentUser.id);

  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [roleCode, setRoleCode] = useState("user");
  const [selectedPerms, setSelectedPerms] = useState([]);

  const visiblePermissions = (metadata?.permissions || []).filter(
    (perm) =>
      !HIDDEN_PERMISSION_CODES.has(perm.code) &&
      (roleCode === "admin" || !ADMIN_ONLY_PERMISSION_CODES.has(perm.code))
  );

  useEffect(() => {
    setError("");
    if (!open) return;

    if (editingUser) {
      const initialRole = editingUser.role?.code || "user";
      const initialPerms = editingUser.permissions || [];
      setFullName(editingUser.full_name || "");
      setUsername(editingUser.username || "");
      setPassword("");
      setRoleCode(initialRole);
      setSelectedPerms(
        initialRole === "admin"
          ? initialPerms
          : initialPerms.filter((code) => !ADMIN_ONLY_PERMISSION_CODES.has(code))
      );
    } else {
      setFullName("");
      setUsername("");
      setPassword("");
      setRoleCode("user");
      setSelectedPerms(metadata?.role_default_permissions?.user || []);
    }
  }, [open, editingUser, metadata, setError]);

  const handleRoleChange = (nextRole) => {
    setRoleCode(nextRole);
    const defaults = metadata?.role_default_permissions?.[nextRole] || [];
    setSelectedPerms(defaults);
  };

  const togglePerm = (code) => {
    setSelectedPerms((prev) =>
      prev.includes(code) ? prev.filter((item) => item !== code) : [...prev, code]
    );
  };

  const buildOverrides = () => {
    const defaults = new Set(metadata?.role_default_permissions?.[roleCode] || []);
    const selected = new Set(selectedPerms);
    const overrides = [];
    for (const perm of visiblePermissions) {
      const inDefault = defaults.has(perm.code);
      const inSelected = selected.has(perm.code);
      if (inDefault !== inSelected) {
        overrides.push({ permission_code: perm.code, granted: inSelected });
      }
    }
    return overrides;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isEditing && !USERNAME_REGEX.test(username)) {
      setError(USERNAME_RULE_TEXT);
      return;
    }

    try {
      await run(async () => {
        const overrides = buildOverrides();
        if (isEditing) {
          const payload = {
            full_name: fullName.trim(),
            role_code: roleCode,
            permission_overrides: overrides,
          };
          if (password.trim()) payload.password = password;
          await usersService.updateUser(editingUser.id, payload);
        } else {
          await usersService.createUser({
            full_name: fullName.trim(),
            username,
            password,
            role_code: roleCode,
            department_id: null,
            permission_overrides: overrides,
          });
        }
        onSaved?.();
        onClose();
      });
    } catch {
      // Erro exibido pelo useAsyncAction
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      maxWidth="max-w-3xl"
      title={isEditing ? "Editar Usuário" : "Cadastrar Usuário"}
      subtitle="Defina os dados corporativos e permissões de acesso às notas fiscais."
    >
      <form onSubmit={handleSubmit} className="px-6 py-5 flex flex-col gap-gutter-md">
        {error ? (
          <div className="rounded bg-light-error-container text-light-on-error-container px-4 py-3 font-body text-body-sm">
            {error}
          </div>
        ) : null}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">Nome completo</span>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Ex.: Camila Almeida"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-label text-label-md text-light-on-surface">Usuário</span>
              {!isEditing ? (
                <span className="font-mono text-[11px] text-light-on-surface-variant tabular-nums">
                  {username.length}/20
                </span>
              ) : null}
            </div>
            <input
              type="text"
              required
              disabled={isEditing}
              maxLength={20}
              autoComplete="off"
              value={username}
              onChange={(e) => {
                setUsername(e.target.value);
                if (error) setError("");
              }}
              placeholder="Ex.: CamilaAlmeida"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md font-mono disabled:opacity-60"
            />
            {!isEditing ? (
              <span className="font-body text-[11px] text-light-on-surface-variant">
                {USERNAME_RULE_TEXT}
              </span>
            ) : null}
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-md">
          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">
              Perfil de acesso
            </span>
            <select
              value={roleCode}
              onChange={(e) => handleRoleChange(e.target.value)}
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            >
              {(metadata?.roles || []).map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">
              {!isEditing
                ? "Senha temporária inicial"
                : isEditingSelf
                  ? "Nova senha (opcional)"
                  : "Nova senha temporária (opcional)"}
            </span>
            <input
              type="password"
              required={!isEditing}
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Mínimo de 8 caracteres"
              className="w-full h-[42px] rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
            <span className="font-body text-[11px] text-light-on-surface-variant">
              {!isEditing
                ? "No primeiro acesso, o usuário precisará definir uma nova senha pessoal."
                : isEditingSelf
                  ? "Deixe em branco para manter sua senha atual."
                  : "Ao definir uma nova senha, ela servirá apenas para o próximo acesso e o usuário deverá trocá-la em seguida."}
            </span>
          </label>
        </div>

        <fieldset className="rounded bg-light-surface-container-low/50 border border-light-outline-variant/40 p-4">
          <legend className="font-label text-label-md text-light-on-surface px-1">
            Permissões específicas
          </legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm pt-1">
            {visiblePermissions.map((perm) => (
              <label key={perm.id} className="inline-flex items-center gap-gutter-sm cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedPerms.includes(perm.code)}
                  onChange={() => togglePerm(perm.code)}
                  className="rounded-sm border-light-outline-variant text-light-primary focus:ring-light-primary"
                />
                <span className="font-body text-body-md text-light-on-surface">{perm.name}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <footer className="flex items-center justify-end gap-gutter-sm pt-4 border-t border-light-outline-variant/40">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button variant="primary" type="submit" disabled={loading}>
            {loading ? "Salvando..." : "Salvar usuário"}
          </Button>
        </footer>
      </form>
    </Modal>
  );
}
