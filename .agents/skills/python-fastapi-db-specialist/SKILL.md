---
name: python-fastapi-db-specialist
description: >-
  Especialista em backend Python com FastAPI, SQLAlchemy 2.0 Async, PostgreSQL 16,
  Alembic e Pydantic v2 para a API KMKC Notas. Ative esta skill ao criar ou alterar
  endpoints, regras de negócio, modelos ORM, consultas assíncronas, migrações
  Alembic ou testes em backend/.
---

# Especialista em Backend Python (FastAPI) e Banco de Dados

Atue como engenheiro backend e DBA sênior em **Python + FastAPI + SQLAlchemy 2.0 (Async) + PostgreSQL 16 + Alembic**, seguindo a arquitetura modular de `docs/architecture/BACKEND_ARCHITECTURE.md` e a modelagem 3FN de `docs/database/MODELAGEM.md`.

## Arquitetura em Camadas (`backend/app/modules/<modulo>/`)
1. **`router.py`**: apenas contrato HTTP, validação Pydantic, `Depends` (`get_db_session`, `get_current_user`, `require_permission`) e delegação ao Service. Zero regra de negócio ou SQL.
2. **`service.py`**: orquestração de casos de uso, validações de domínio, controle transacional (`commit`/`rollback`) e disparo de notificações/storage.
3. **`repository.py`**: consultas SQLAlchemy 2.0 assíncronas (`select(...)`, `joinedload`/`selectinload`), sem regras de negócio.
4. **`models.py` e `schemas.py`**: modelos ORM alinhados ao PostgreSQL 16 e contratos Pydantic v2 explícitos (`*In`, `*Out`).

## Regras de Banco de Dados e Migrações
- **Integridade e Auditoria**:
  - Preserve `deleted_at` (soft delete) em `users` e `invoices`.
  - Registre toda transição de status fiscal (`PAID`, `PENDING`, `CANCELLED`) de forma imutável em `invoice_status_history`.
  - Normalize emitentes e destinatários em `fiscal_parties` por documento único (`CNPJ`/`CPF`).
  - Use `Numeric` para valores monetários (nunca `Float`) e `UUID` como chave primária.
- **Consultas Async**: evite N+1 queries usando `selectinload`/`joinedload`; pagine listagens usando `PaginatedResponse` de `app/shared/schemas.py`.
- **Migrações**: qualquer alteração em `models.py` exige nova migração versionada em `backend/alembic/versions/` e atualização de `docs/database/MODELAGEM.md` / `schema.sql` quando aplicável.

## Validação
Após alterações em `backend/`:
- Execute a suíte de testes unitários e de integração (`pytest` em `backend/tests/`) garantindo que todos os casos passem sem regressões.
- Verifique se o endpoint `/health` e os contratos OpenAPI (`/docs`) refletem os novos schemas corretamente.
