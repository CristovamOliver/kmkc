# KMKC Notas — Portal Corporativo de Notas Fiscais

Sistema web corporativo para recebimento, extração automática, controle e exportação contábil de **Notas Fiscais (NF-e e NFS-e)** em **PDF DANFE** e **XML** da **KMKC Transportes & Turismo (Matriz)**.

## Documentação da Arquitetura

- **Banco de Dados (Modelagem Conceitual, Lógica, Física 3FN, ER e Dicionário)**: [MODELAGEM.md](docs/database/MODELAGEM.md)
- **Script SQL DDL (PostgreSQL 16)**: [schema.sql](docs/database/schema.sql)
- **Arquitetura Backend (Python + FastAPI)**: [BACKEND_ARCHITECTURE.md](docs/architecture/BACKEND_ARCHITECTURE.md)
- **Arquitetura Frontend (React + Vite)**: [FRONTEND_ARCHITECTURE.md](docs/architecture/FRONTEND_ARCHITECTURE.md)
- **Infraestrutura Docker & Comandos Operacionais**: [DOCKER.md](docs/devops/DOCKER.md)

## Início Rápido com Docker

```bash
cp .env.example .env
docker compose up -d --build
```

- **Frontend React**: http://localhost:5173
- **API Swagger UI**: http://localhost:8000/docs
- **API ReDoc**: http://localhost:8000/redoc
- **Credencial Inicial (Seed)**: `lucas.oliveira@kmkctransportes.com.br` / `Kmkc@2026!`
