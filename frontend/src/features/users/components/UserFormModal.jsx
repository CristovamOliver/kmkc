import { useEffect, useState } from "react";
import { Button } from "../../../components/ui/Button";
import { Modal } from "../../../components/ui/Modal";
import { useAsyncAction } from "../../../hooks/useAsyncAction";
import { usersService } from "../../../services/usersService";

export function UserFormModal({ open, editingUser, metadata, onClose, onSaved }) {
  const { loading, error, setError, run } = useAsyncAction();
  const isEditing = Boolean(editingUser);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [roleCode, setRoleCode] = useState("user");
  const [departmentId, setDepartmentId] = useState("");
  const [selectedPerms, setSelectedPerms] = useState([]);

  useEffect(() => {
    setError("");
    if (!open) return;

    if (editingUser) {
      setFullName(editingUser.full_name || "");
      setEmail(editingUser.email || "");
      setPassword("");
      setRoleCode(editingUser.role?.code || "user");
      setDepartmentId(editingUser.department?.id || "");
      setSelectedPerms(editingUser.permissions || []);
    } else {
      setFullName("");
      setEmail("");
      setPassword("");
      setRoleCode("user");
      setDepartmentId(metadata?.departments?.[0]?.id || "");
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
    for (const perm of metadata?.permissions || []) {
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
          email: email.trim().toLowerCase(),
          password,
          role_code: roleCode,
          department_id: departmentId || null,
          permission_overrides: overrides,
        });
      }
      onSaved?.();
      onClose();
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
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
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            />
          </label>

          <label className="flex flex-col gap-gutter-xs">
            <span className="font-label text-label-md text-light-on-surface">
              E-mail corporativo
            </span>
            <input
              type="email"
              required
              disabled={isEditing}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="camila@kmkctransportes.com.br"
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md disabled:opacity-60"
            />
          </label>

          {!isEditing ? (
            <label className="flex flex-col gap-gutter-xs">
              <span className="font-label text-label-md text-light-on-surface">Departamento</span>
              <select
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
                className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
              >
                {(metadata?.departments || []).map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}

          <label className={`flex flex-col gap-gutter-xs ${isEditing ? "sm:col-span-2" : ""}`}>
            <span className="font-label text-label-md text-light-on-surface">
              Perfil de acesso
            </span>
            <select
              value={roleCode}
              onChange={(e) => handleRoleChange(e.target.value)}
              className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
            >
              {(metadata?.roles || []).map((r) => (
                <option key={r.id} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="flex flex-col gap-gutter-xs">
          <span className="font-label text-label-md text-light-on-surface">
            {isEditing ? "Nova senha (deixe em branco para manter)" : "Senha inicial"}
          </span>
          <input
            type="password"
            required={!isEditing}
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Mínimo de 8 caracteres"
            className="rounded bg-light-surface-container-lowest border border-light-outline-variant/70 px-3 py-2 text-body-md"
          />
        </label>

        <fieldset className="rounded bg-light-surface-container-low/50 border border-light-outline-variant/40 p-4 flex flex-col gap-gutter-sm">
          <legend className="font-label text-label-md text-light-on-surface px-1">
            Permissões específicas
          </legend>
          {(metadata?.permissions || []).map((perm) => (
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
