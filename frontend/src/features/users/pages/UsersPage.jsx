import { useCallback, useEffect, useState } from "react";
import { AppShell } from "../../../components/layout/AppShell";
import { Button } from "../../../components/ui/Button";
import { GlassCard } from "../../../components/ui/GlassCard";
import { Pagination } from "../../../components/ui/Pagination";
import { extractErrorMessage } from "../../../services/apiClient";
import { usersService } from "../../../services/usersService";
import { useAuth } from "../../../store/AuthContext";
import { formatDateTimeBR, getInitials } from "../../../utils/formatters";
import { ChangePasswordModal } from "../../auth/components/ChangePasswordModal";
import { DeactivateUserModal } from "../components/DeactivateUserModal";
import { UserFormModal } from "../components/UserFormModal";

export function UsersPage() {
  const { user: currentUser, hasPermission } = useAuth();
  const canManageUsers = hasPermission("users:manage");

  const [page, setPage] = useState(1);
  const pageSize = 10;

  const [metadata, setMetadata] = useState(null);
  const [summary, setSummary] = useState({ active_users: 0, admins: 0, standard_users: 0 });
  const [usersPage, setUsersPage] = useState({ items: [], total: 0, page: 1, total_pages: 0 });
  const [loading, setLoading] = useState(canManageUsers);
  const [loadError, setLoadError] = useState("");

  const [formOpen, setFormOpen] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [deactivateTarget, setDeactivateTarget] = useState(null);
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);

  const loadUsers = useCallback(async () => {
    if (!canManageUsers) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError("");
    try {
      const [metaRes, sumRes, listRes] = await Promise.all([
        usersService.getMetadata(),
        usersService.getSummary(),
        usersService.listUsers({
          page,
          page_size: pageSize,
        }),
      ]);
      setMetadata(metaRes);
      setSummary(sumRes);
      setUsersPage(listRes);
    } catch (err) {
      setLoadError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [canManageUsers, page]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const displayedUsers = canManageUsers
    ? usersPage.items
    : currentUser
      ? [currentUser]
      : [];

  return (
    <AppShell showSearch={false}>
      <section className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-md">
        <div>
          <h1 className="font-headline text-headline-lg text-light-on-surface">
            {canManageUsers ? "Gerenciamento de Usuários" : "Meu Usuário"}
          </h1>
          <p className="font-body text-body-md text-light-on-surface-variant">
            {canManageUsers
              ? "Controle acessos, perfis (Administrador e Usuário) e permissões da equipe KMKC."
              : "Consulte os dados do seu perfil e gerencie sua senha de acesso ao portal."}
          </p>
        </div>
        {canManageUsers ? (
          <Button
            variant="primary"
            icon="person_add"
            onClick={() => {
              setEditingUser(null);
              setFormOpen(true);
            }}
          >
            Novo usuário
          </Button>
        ) : null}
      </section>

      {canManageUsers ? (
        <section className="grid grid-cols-1 sm:grid-cols-3 gap-gutter-md items-stretch">
          <GlassCard className="h-full p-gutter-lg flex items-center justify-between gap-gutter-md">
            <div>
              <span className="font-title text-title-md text-light-on-surface-variant">
                Usuários ativos
              </span>
              <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums mt-1">
                {summary.active_users}
              </p>
            </div>
            <span className="inline-flex items-center justify-center w-11 h-11 rounded bg-light-primary-container/10 text-light-primary">
              <span className="material-symbols-outlined text-[22px]" aria-hidden="true">
                group
              </span>
            </span>
          </GlassCard>

          <GlassCard className="h-full p-gutter-lg flex items-center justify-between gap-gutter-md">
            <div>
              <span className="font-title text-title-md text-light-on-surface-variant">
                Administradores
              </span>
              <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums mt-1">
                {summary.admins}
              </p>
            </div>
            <span className="inline-flex items-center justify-center w-11 h-11 rounded bg-light-secondary-container text-light-on-secondary-container">
              <span className="material-symbols-outlined text-[22px]" aria-hidden="true">
                admin_panel_settings
              </span>
            </span>
          </GlassCard>

          <GlassCard className="h-full p-gutter-lg flex items-center justify-between gap-gutter-md">
            <div>
              <span className="font-title text-title-md text-light-on-surface-variant">
                Usuários padrão
              </span>
              <p className="font-headline text-display-lg-mobile sm:text-display-lg text-light-on-surface tabular-nums mt-1">
                {summary.standard_users}
              </p>
            </div>
            <span className="inline-flex items-center justify-center w-11 h-11 rounded bg-success-container text-on-success-container">
              <span className="material-symbols-outlined text-[22px]" aria-hidden="true">
                badge
              </span>
            </span>
          </GlassCard>
        </section>
      ) : null}

      <section className="w-full overflow-x-auto rounded-md bg-light-surface-container-lowest/75 backdrop-blur-xl border border-light-surface-bright shadow-sm">
        <table className="w-full text-left border-collapse">
          <thead className="bg-light-surface-container-low/60 border-b border-light-outline-variant/40">
            <tr>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">
                Colaborador
              </th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">
                Perfil de acesso
              </th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">
                Último acesso
              </th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md">
                Status
              </th>
              <th scope="col" className="px-4 py-3 text-light-on-surface-variant font-label text-label-md text-center">
                Ações
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-light-outline-variant/30">
            {loadError ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center">
                  <div className="flex flex-col items-center gap-2 text-light-error font-body text-body-sm">
                    <span>{loadError}</span>
                    <button
                      type="button"
                      onClick={loadUsers}
                      className="underline font-label text-label-md"
                    >
                      Tentar novamente
                    </button>
                  </div>
                </td>
              </tr>
            ) : loading ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant"
                >
                  Carregando usuários...
                </td>
              </tr>
            ) : displayedUsers.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center font-body text-body-md text-light-on-surface-variant"
                >
                  Nenhum colaborador encontrado para os critérios informados.
                </td>
              </tr>
            ) : (
              displayedUsers.map((u) => (
                <tr key={u.id} className="hover:bg-light-surface-container-low/50 transition-colors">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-gutter-sm">
                      <div
                        className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 ${
                          u.role.code === "admin" || u.role.code === "super_admin"
                            ? "bg-light-primary-container text-light-on-primary"
                            : "bg-light-surface-container-high text-light-on-surface"
                        }`}
                      >
                        <span className="font-label text-label-md">{getInitials(u.full_name)}</span>
                      </div>
                      <div className="flex flex-col">
                        <span className="font-body text-body-md font-medium">{u.full_name}</span>
                        <span className="font-mono text-body-sm text-light-on-surface-variant">
                          {u.username}
                        </span>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-label text-label-md ${
                        u.role.code === "admin" || u.role.code === "super_admin"
                          ? "bg-light-primary-container/10 text-light-primary"
                          : "bg-light-surface-container text-light-on-surface"
                      }`}
                    >
                      <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                        {u.role.code === "admin" || u.role.code === "super_admin"
                          ? "shield_person"
                          : "person"}
                      </span>
                      {u.role.name}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-body text-body-md tabular-nums">
                    {u.last_login_at ? formatDateTimeBR(u.last_login_at) : "Nunca acessou"}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-col items-start gap-1">
                      {u.is_active ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-success-container text-on-success-container font-label text-label-md">
                          <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                            check_circle
                          </span>
                          Ativo
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-light-error-container text-light-on-error-container font-label text-label-md">
                          <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                            block
                          </span>
                          Inativo
                        </span>
                      )}
                      {u.is_active && u.must_change_password ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-warning-container text-on-warning-container font-label text-[11px]">
                          <span className="material-symbols-outlined text-[13px]" aria-hidden="true">
                            lock_reset
                          </span>
                          Troca de senha pendente
                        </span>
                      ) : null}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-center">
                    <div className="inline-flex items-center justify-center gap-gutter-xs">
                      {canManageUsers ? (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingUser(u);
                              setFormOpen(true);
                            }}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low font-label text-label-md"
                          >
                            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                              edit
                            </span>
                            Editar
                          </button>
                          {u.is_active && u.id !== currentUser?.id ? (
                            <button
                              type="button"
                              onClick={() => setDeactivateTarget(u)}
                              aria-label="Desativar usuário"
                              className="inline-flex items-center justify-center w-8 h-8 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-secondary hover:bg-light-secondary-container"
                            >
                              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                                person_off
                              </span>
                            </button>
                          ) : null}
                        </>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setChangePasswordOpen(true)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded bg-light-surface-container-lowest border border-light-outline-variant/60 text-light-on-surface hover:bg-light-surface-container-low font-label text-label-md"
                        >
                          <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                            lock_reset
                          </span>
                          Alterar senha
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>

        {canManageUsers ? (
          <Pagination
            page={usersPage.page}
            totalPages={usersPage.total_pages}
            total={usersPage.total}
            pageSize={pageSize}
            itemLabel="usuários"
            onPageChange={setPage}
          />
        ) : null}
      </section>

      {canManageUsers ? (
        <>
          <UserFormModal
            open={formOpen}
            editingUser={editingUser}
            metadata={metadata}
            onClose={() => setFormOpen(false)}
            onSaved={loadUsers}
          />

          <DeactivateUserModal
            targetUser={deactivateTarget}
            onClose={() => setDeactivateTarget(null)}
            onDeactivated={loadUsers}
          />
        </>
      ) : null}

      <ChangePasswordModal
        open={changePasswordOpen}
        onClose={() => setChangePasswordOpen(false)}
      />
    </AppShell>
  );
}
