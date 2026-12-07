# Arquitetura do Frontend — KMKC Notas (React + Vite)

## 1. Visão Geral

O frontend do **KMKC Notas** é desenvolvido em **React 18 + Vite + TailwindCSS**, implementando fielmente o **KMKC Notas — Design System** (estética *Apple-inspired Glassmorphism*, tipografia `Red Hat Text`, `Instrument Sans` e `Spline Sans Mono`, e ícones `Material Symbols Outlined`) com **Feature-Based Architecture**.

## 2. Estrutura de Diretórios

```text
frontend/
├── Dockerfile                    # Multi-stage Node build -> Nginx unprivileged
├── .dockerignore
├── nginx.conf                    # SPA fallback + proxy reverso /api para backend
├── index.html
├── package.json
├── vite.config.js
├── tailwind.config.js
├── postcss.config.js
└── src/
    ├── main.jsx                  # Entry point React + AuthProvider
    ├── App.jsx                   # Shell raiz com BrowserRouter e AppRoutes
    ├── config/
    │   └── env.js                # Variáveis VITE_* centralizadas
    ├── styles/
    │   └── index.css             # Tokens Tailwind, glassmorphism e prefers-reduced-motion
    ├── services/
    │   ├── apiClient.js          # Instância Axios + interceptors (Bearer JWT, auto-refresh, erros)
    │   ├── authService.js        # Login, refresh, logout, forgot/reset password
    │   ├── invoicesService.js    # Dashboard, parse-preview, upload, listagem, status, downloads
    │   ├── reportsService.js     # Resumo, geração CSV/ZIP/PDF, histórico e download
    │   ├── usersService.js       # CRUD de usuários, metadata e desativação
    │   └── notificationsService.js
    ├── store/
    │   └── AuthContext.jsx       # Estado global de autenticação, permissões e sessão persistente
    ├── hooks/
    │   ├── useDebounce.js        # Debounce para busca global e filtros
    │   └── useAsyncAction.js     # Padronização de loading e tratamento de erros na UI
    ├── routes/
    │   ├── AppRoutes.jsx         # Definição centralizada de rotas
    │   └── ProtectedRoute.jsx    # Guarda de autenticação e permissão granular
    ├── components/
    │   ├── layout/
    │   │   ├── AppShell.jsx      # Layout desktop (Sidebar 256px) + Drawer mobile
    │   │   ├── Sidebar.jsx
    │   │   └── Topbar.jsx        # Busca global e sino de notificações real
    │   └── ui/
    │       ├── Badge.jsx         # Badges fiscais (Pago, Pendente, Cancelada, Entrada, Saída)
    │       ├── BrandLogo.jsx     # Identidade visual KMKC Transportes & Turismo
    │       ├── Button.jsx
    │       ├── GlassCard.jsx
    │       ├── Modal.jsx
    │       └── Pagination.jsx
    └── features/
        ├── auth/
        │   └── pages/
        │       ├── LoginPage.jsx          # Login + Recuperação de senha
        │       └── ResetPasswordPage.jsx  # Redefinição via token
        ├── dashboard/
        │   ├── pages/DashboardPage.jsx
        │   └── components/WeeklyVolumeChart.jsx
        ├── invoices/
        │   ├── pages/InvoicesPage.jsx
        │   ├── components/UploadInvoiceModal.jsx   # Dropzone PDF/XML + pré-leitura automática
        │   └── components/InvoiceDetailModal.jsx   # Chave 44 dígitos, histórico, baixa/cancelamento
        ├── reports/
        │   ├── pages/ReportsPage.jsx
        │   └── components/ExportReportModal.jsx
        └── users/
            ├── pages/UsersPage.jsx
            ├── components/UserFormModal.jsx
            └── components/DeactivateUserModal.jsx
```

## 3. Responsabilidade de Cada Camada

1. **Services (`services/`)**: Centralizam toda comunicação HTTP com o backend via `apiClient.js`, que injeta o `Authorization: Bearer` token, renova sessões expiradas automaticamente via `/auth/refresh` e normaliza mensagens de erro da API.
2. **Store (`store/`)**: Gerencia estado global mínimo e necessário (usuário autenticado, tokens e verificação de permissões `hasPermission`).
3. **Hooks (`hooks/`)**: Encapsulam comportamentos reutilizáveis (`useDebounce`, `useAsyncAction`) sem acoplar lógica de API diretamente aos componentes visuais.
4. **Routes (`routes/`)**: Centralizam rotas públicas (`/login`, `/redefinir-senha`) e protegidas (`ProtectedRoute` com checagem de permissão como `users:manage`).
5. **Shared Components (`components/ui`, `components/layout`)**: Biblioteca coesa do Design System KMKC reutilizada em todas as features.
6. **Features (`features/`)**: Módulos independentes organizados por domínio de negócio (`auth`, `dashboard`, `invoices`, `reports`, `users`).
