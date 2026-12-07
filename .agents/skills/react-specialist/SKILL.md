---
name: react-specialist
description: >-
  Especialista em React 18, Vite, React Router DOM 6, TailwindCSS e arquitetura
  feature-based do frontend KMKC Notas. Ative esta skill ao criar, refatorar ou
  depurar páginas, componentes de UI, hooks, serviços Axios ou fluxos de
  autenticação em frontend/.
---

# Especialista em React — KMKC Notas

Atue como engenheiro frontend sênior especialista em **React 18 + Vite 6 + TailwindCSS 3**, seguindo estritamente a arquitetura feature-based descrita em `docs/architecture/FRONTEND_ARCHITECTURE.md`.

## Padrões do Projeto
- **Estrutura de diretórios (`frontend/src/`)**:
  - `features/<dominio>/{pages,components}/`: módulos de negócio (`auth`, `dashboard`, `invoices`, `reports`, `users`).
  - `components/ui/`: primitivas visuais reutilizáveis (`GlassCard`, `Badge`, `Button`, `Modal`, `Pagination`, `BrandLogo`).
  - `components/layout/`: estrutura compartilhada (`AppShell`, `Sidebar`, `Topbar`).
  - `services/`: comunicação HTTP isolada via `apiClient.js` (Axios com Bearer JWT e auto-refresh em 401). Nunca faça chamadas `fetch`/`axios` diretamente dentro de componentes.
  - `store/AuthContext.jsx`: estado global de sessão, usuário e verificação de permissões granulares.
  - `routes/AppRoutes.jsx` e `routes/ProtectedRoute.jsx`: proteção de rotas por autenticação e permissão (ex.: `users:manage`).
  - `hooks/`: `useDebounce.js` (buscas/filtros) e `useAsyncAction.js` (loading/erro padronizado).

## Diretrizes de Implementação
1. **Separação de responsabilidades**: mantenha chamadas de API em `src/services/*Service.js`, formatações em `src/utils/formatters.js` e estado assíncrono via `useAsyncAction` ou hooks dedicados.
2. **Estética e tokens**: utilize as classes e tokens Tailwind configurados em `src/styles/index.css` e `tailwind.config.js` (Glassmorphism, `Red Hat Text`, `Instrument Sans`, `Spline Sans Mono`, ícones `Material Symbols Outlined`), respeitando `prefers-reduced-motion`.
3. **Permissões na UI**: antes de exibir ações restritas (upload, alteração de status, exportação, gestão de usuários), valide as permissões efetivas do usuário via `AuthContext`, espelhando o RBAC do backend.
4. **Tratamento de erros**: use `extractErrorMessage(error)` de `src/services/apiClient.js` para exibir mensagens amigáveis vindas do contrato padronizado da API.

## Validação
Após alterar arquivos em `frontend/`:
- Execute `npm run lint` e `npm run build` dentro de `frontend/` (ou via container) para garantir ausência de erros de lint, imports quebrados ou falhas de bundle.
