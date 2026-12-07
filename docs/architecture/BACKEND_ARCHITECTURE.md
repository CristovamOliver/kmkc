# Arquitetura do Backend — KMKC Notas API (FastAPI)

## 1. Visão Geral

A API do **KMKC Notas** é construída com **Python + FastAPI**, **SQLAlchemy 2.0 (Async)**, **Pydantic v2** e **Alembic**, seguindo **Feature-Based Modular Architecture** combinada com princípios de **Clean Architecture**.

## 2. Estrutura de Diretórios

```text
backend/
├── alembic/
│   ├── versions/                 # Migrações versionadas do banco PostgreSQL
│   ├── env.py                    # Ambiente assíncrono do Alembic
│   └── script.py.mako
├── alembic.ini
├── pyproject.toml
├── requirements.txt
├── scripts/
│   ├── entrypoint.sh             # Lock de migração, Alembic upgrade, seed e start Uvicorn
│   └── seed.py                   # Seed idempotente (Matriz KMKC, perfis, permissões, admin)
├── app/
│   ├── main.py                   # App factory, middlewares, registro de routers e exception handlers
│   ├── core/
│   │   ├── config.py             # Pydantic Settings centralizado (.env)
│   │   ├── database.py           # Engine assíncrona, async_sessionmaker e DeclarativeBase
│   │   ├── security.py           # Hash de senha (argon2id/scrypt) e JWT (access/refresh)
│   │   ├── exceptions.py         # Exceções de domínio e handlers HTTP padronizados
│   │   ├── logging.py            # Logs estruturados em JSON
│   │   └── dependencies.py       # Injeção de dependências (sessão, usuário atual, permissões)
│   ├── shared/
│   │   ├── schemas.py            # Contratos compartilhados (PaginatedResponse, ErrorResponse)
│   │   └── storage.py            # Camada de armazenamento de arquivos (PDF/XML/Relatórios)
│   └── modules/
│       ├── auth/                 # Login, refresh token, logout, esqueci minha senha / reset
│       ├── users/                # CRUD de colaboradores, departamentos, perfis e permissões
│       ├── fiscal_parties/       # Normalização e busca de emitentes e destinatários por CNPJ/CPF
│       ├── invoices/             # Upload PDF/XML, parser automático, listagem, status e dashboard KPIs
│       ├── reports/              # Geração e histórico de exportações CSV, ZIP (XML+PDF) e PDF
│       └── notifications/        # Notificações operacionais por usuário
└── tests/
    ├── conftest.py
    ├── unit/                     # Testes isolados de segurança e parser XML/PDF
    └── integration/              # Testes end-to-end dos endpoints FastAPI com banco assíncrono
```

## 3. Responsabilidade de Cada Camada

1. **Routers (`router.py`)**:
   - Recebem requisições HTTP, validam entrada via schemas Pydantic, resolvem dependências (`Depends`) e delegam integralmente aos Services.
   - Não contêm regras de negócio nem consultas SQL.
2. **Services / Use Cases (`service.py`)**:
   - Orquestram as regras de negócio (transições de status `Pendente -> Pago / Cancelada`, cálculo de permissões efetivas, extração de XML/PDF, transações ACID, geração de notificações e relatórios).
   - Independentes do protocolo HTTP.
3. **Repositories (`repository.py`)**:
   - Abstraem exclusivamente a persistência com SQLAlchemy 2.0 Async (`select`, `insert`, `update`, paginação, filtros e lock transacional `with_for_update`).
4. **Models (`models.py`)**:
   - Mapeamento ORM SQLAlchemy 2.0 alinhado 1:1 ao modelo relacional 3FN.
5. **Schemas (`schemas.py`)**:
   - Contratos Pydantic v2 estritos de entrada (`Create`, `Update`, `Filters`) e saída (`Response`), impedindo vazamento de `password_hash` ou hashes de tokens.
6. **Core & Shared (`core/`, `shared/`)**:
   - Infraestrutura transversal: configurações via ambiente, banco de dados, segurança OAuth2/JWT, exceções globais, logging JSON estruturado e storage de arquivos.

## 4. Fluxo de Comunicação Entre Camadas

```text
Cliente HTTP (React)
   │
   ▼
FastAPI Router (validação Pydantic + Auth/Permission Depends)
   │
   ▼
Service / Use Case (regras de negócio, parser XML/PDF, transações, auditoria)
   │
   ├──► Repository (SQLAlchemy 2.0 AsyncSession) ──► PostgreSQL 16
   │
   └──► FileStorageService (SHA-256 + gravação atômica) ──► Volume Persistente (/app/storage)
```
