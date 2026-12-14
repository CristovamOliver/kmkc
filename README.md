<div align="center">

<img src="frontend/src/assets/kmkc-logo.png" alt="KMKC Transportes & Turismo" width="150" />

# KMKC Notas

**Portal Corporativo de Gestão de Notas Fiscais (PDF DANFE & XML) e Exportação Contábil**  
*KMKC Transportes & Turismo — Matriz*

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=111827)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

</div>

---

## Visão Geral

O **KMKC Notas** centraliza o recebimento, a extração automática de metadados fiscais, o controle financeiro por cliente e a geração assíncrona de pacotes contábeis de **NF-e e NFS-e** (PDF DANFE e XML).

### Principais Funcionalidades

- **Home (Dashboard):** indicadores consolidados por competência (total de notas, variação semanal, pagas e pendentes), gráfico de volume semanal e tabela das 10 notas mais recentes com ordenação por coluna.
- **Clientes & Notas Fiscais:** tela unificada para upload individual ou em lote (até **10 arquivos** de até **60 MB** cada), extração automática de chave de acesso, valor, data e destinatário (incluindo clientes estrangeiros sem CPF/CNPJ), pré-visualização de PDF, edição de metadados, filtros por período (`Últimos 7 dias`, `Últimos 14 dias`, por mês ou `Todo o período`) e exportação individual por cliente.
- **Relatórios Assíncronos em Background:** geração desacoplada via **Worker Python** (`PostgreSQL LISTEN/NOTIFY` + `FOR UPDATE SKIP LOCKED`) de planilhas **Excel (`.xlsx`)**, resumos em **PDF** e pacotes contábeis **`.zip`** (planilha + PDFs + XMLs), com cálculo automático de comissão (`Valor pago com comissão` e `Valor pendente`) e limpeza automática de arquivos após 30 dias.
- **Usuários & RBAC Granular:** perfis `super_admin`, `admin` e `user`, permissões específicas por usuário (`invoices:upload`, `invoices:edit`, `invoices:delete`, `invoices:download`, `reports:export`, `users:manage`), troca obrigatória de senha após redefinição administrativa e alteração voluntária de senha com revogação de outras sessões ativas.
- **Monitoramento do Sistema (`super_admin`):** painel em tempo real de CPU, memória, disco, armazenamento de documentos, banco de dados e status dos containers via proxy Docker somente leitura.

---

## Arquitetura

```mermaid
flowchart LR
    Client["Navegador / PWA<br/>React 18 + Vite"] -->|"/api/v1 (HTTP/JWT)"| API["Backend API<br/>FastAPI Async"]
    API -->|"SQLAlchemy 2.0 Async"| DB[("PostgreSQL 16<br/>Dados + Fila LISTEN/NOTIFY")]
    API -->|"Leitura / Escrita"| Storage[("Volume Storage<br/>PDFs, XMLs e Relatórios")]
    DB -->|"NOTIFY report_jobs"| Worker["Report Worker<br/>Python Asyncio"]
    Worker -->|"Gera .xlsx / .pdf / .zip"| Storage
    API -->|"Read-only HTTP"| Proxy["Docker Socket Proxy"]
```

### Serviços Docker

| Serviço | Container (Dev) | Porta | Responsabilidade |
| :--- | :--- | :---: | :--- |
| **frontend** | `kmkc-frontend-dev` | `5173` | SPA React 18 + TailwindCSS + PWA com proxy `/api` para o backend |
| **backend** | `kmkc-backend-dev` | `8000` | API REST FastAPI, autenticação JWT, parser PDF/XML e agendamento de jobs |
| **worker** | `kmkc-worker-dev` | — | Processamento assíncrono de relatórios (`.xlsx`, `.pdf`, `.zip`) e limpeza de expirados |
| **postgres** | `kmkc-postgres-dev` | `5432` | Banco relacional PostgreSQL 16 (11 tabelas, migrações Alembic) e fila de jobs |
| **docker-proxy** | `kmkc-docker-proxy-dev` | `2375` *(interno)* | Proxy somente leitura do Docker socket para o painel de monitoramento |

---

## Stack Tecnológica

| Camada | Tecnologias |
| :--- | :--- |
| **Backend & Worker** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2.0 Async (`asyncpg`), Alembic, Pydantic v2 |
| **Documentos & Parsing** | `defusedxml` (XML seguro), `pypdf` (extração DANFE), `openpyxl` (Excel), `ReportLab` (PDF), `Pillow` |
| **Segurança** | `argon2-cffi` (Argon2id), `PyJWT` (HS256), Refresh Token com rotação e detecção de reuso, Rate Limiting |
| **Frontend** | React 18, Vite 6, React Router DOM 6, TailwindCSS 3, Axios, `vite-plugin-pwa` |
| **Qualidade & Infra** | Pytest + `pytest-asyncio` + `httpx` (35 testes), ESLint, Docker & Docker Compose, Nginx (prod) |

---

## Estrutura do Projeto

```text
kmkc/
├── backend/
│   ├── alembic/                # Migrações versionadas do PostgreSQL
│   ├── app/
│   │   ├── core/               # Config, database, JWT/Argon2, RBAC, exceções e logging JSON
│   │   ├── modules/            # auth, invoices, clients, reports, users, notifications, system, fiscal_parties
│   │   ├── shared/             # Storage seguro, schemas de paginação e utilitários compartilhados
│   │   └── worker/             # Worker assíncrono (LISTEN/NOTIFY, retry de jobs travados, cleanup 30d)
│   ├── scripts/                # Entrypoint com advisory lock de migração e seed idempotente
│   └── tests/                  # Testes unitários e de integração (API + Worker + Segurança)
├── frontend/
│   ├── public/                 # Ícones e assets PWA
│   └── src/
│       ├── components/         # Design System (Glassmorphism), layout e controles reutilizáveis
│       ├── features/           # auth, dashboard, clients, invoices, reports, users, system
│       ├── routes/             # Controle de rotas protegidas e RBAC
│       ├── services/           # Cliente Axios com refresh automático e serviços por módulo
│       └── store/              # AuthContext, ReportJobsContext e ThemeContext
├── docs/                       # Documentação detalhada (modelagem, arquitetura e DevOps)
├── docker-compose.yml          # Ambiente de desenvolvimento com hot-reload
└── docker-compose.prod.yml     # Ambiente de produção (Nginx + Uvicorn multi-worker + rede isolada)
```

---

## API & Modelo de Dados

Todos os endpoints da aplicação são expostos sob o prefixo `/api/v1` (além de `GET /health`):

| Módulo | Prefixo | Escopo |
| :--- | :--- | :--- |
| **Auth** | `/api/v1/auth` | Login, refresh com rotação, logout, perfil (`/me`), troca forçada e voluntária de senha |
| **Invoices** | `/api/v1/invoices` | KPIs da Home, listagem paginada, upload único e em lote, edição, download, preview e soft-delete |
| **Clients** | `/api/v1/clients` | Visão unificada de clientes/notas, KPIs por período e agrupamento inteligente por nome completo |
| **Reports** | `/api/v1/reports` | Resumo financeiro, disparo assíncrono de relatórios (geral e por cliente), polling de status e download |
| **Users** | `/api/v1/users` | Gestão de usuários, permissões granulares, ativação/desativação e reset de senha |
| **Notifications** | `/api/v1/notifications` | Alertas do usuário autenticado e marcação de leitura |
| **System** | `/api/v1/system` | Telemetria de host, banco, armazenamento e containers (`super_admin`) |

**Tabelas PostgreSQL (11):** `roles`, `permissions`, `role_permissions`, `users`, `user_permissions`, `refresh_tokens`, `fiscal_parties`, `invoices`, `invoice_files`, `fiscal_reports`, `notifications`.

---

## Segurança Aplicada

- **Autenticação:** senhas com hash **Argon2id**, Access Token JWT (15 min) e Refresh Token opaco com rotação e revogação global em caso de reuso.
- **Upload Seguro:** validação de extensão, tamanho máximo (60 MB), assinatura binária (*magic bytes* `%PDF-` / XML), bloqueio de **XXE** via `defusedxml` e isolamento contra *path traversal*.
- **Planilhas Seguras:** neutralização de *formula injection* (`=`, `+`, `-`, `@`) em células Excel e sanitização de nomes de arquivos sem acentos.
- **Proteção HTTP:** rate limiting de login, headers `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` em `/auth` e bloqueio de inicialização em produção sem `JWT_SECRET_KEY` forte (≥ 32 caracteres).

---

## Como Executar

### Desenvolvimento (Docker Compose)

> Pré-requisito: **Docker Desktop** em execução. As variáveis possuem valores padrão para desenvolvimento e podem ser sobrescritas via arquivo `.env` na raiz.

```bash
# Subir todos os serviços (executa migrações Alembic e seed automaticamente)
docker compose up -d --build

# Acompanhar status e saúde dos containers
docker compose ps

# Parar os serviços preservando os dados do banco e storage
docker compose down
```

**Acessos locais:**
- **Portal Web:** http://localhost:5173
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **Healthcheck:** http://localhost:8000/health

**Usuários iniciais (Seed de desenvolvimento):**
- **Administrador:** `lucasoliveira` *(senha configurável via `SEED_ADMIN_PASSWORD`)*
- **Super Admin:** `master` *(senha configurável via `SEED_SUPER_ADMIN_PASSWORD`)*

### Produção

Defina as variáveis obrigatórias em `.env` (`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` com ≥ 32 caracteres e `CORS_ORIGINS`) e execute:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

O portal será servido via Nginx na porta `8080` (`FRONTEND_PROD_PORT`), com o PostgreSQL e o Worker isolados em rede interna.

---

## Testes & Comandos Úteis

```bash
# Testes automatizados do backend (unitários + integração)
docker compose exec -T backend pytest -v

# Verificar versão atual das migrações Alembic
docker compose exec -T backend alembic current

# Lint e build de produção do frontend
docker compose exec -T frontend npm run lint
docker compose exec -T frontend npm run build

# Logs em tempo real do backend e do worker
docker compose logs -f backend worker
```

---

## Documentação Complementar

- [Arquitetura Backend](docs/architecture/BACKEND_ARCHITECTURE.md)
- [Arquitetura Frontend](docs/architecture/FRONTEND_ARCHITECTURE.md)
- [Modelagem de Dados (ER & Dicionário)](docs/database/MODELAGEM.md)
- [DDL PostgreSQL 16](docs/database/schema.sql)
- [Guia Operacional Docker](docs/devops/DOCKER.md)
