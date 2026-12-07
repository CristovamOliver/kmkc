# Infraestrutura Docker & Operações — KMKC Notas

## 1. Arquitetura de Containers

| Serviço | Imagem / Base | Responsabilidade | Portas (Dev) | Portas (Prod) |
|---|---|---|---|---|
| `postgres` | `postgres:16.6-alpine3.20` | Banco de dados relacional 3FN + volumes persistentes | `5432` | Interna (`kmkc_backend_net`) |
| `backend` | `python:3.12-slim-bookworm` (multi-stage, user `kmkc`) | API FastAPI, parser PDF/XML, Alembic e geração de relatórios | `8000` | Interna (via proxy Nginx) |
| `frontend` | `node:20.18-alpine3.20` (dev) / `nginx-unprivileged:1.27.3-alpine` (prod) | SPA React + proxy reverso `/api/` para `http://backend:8000` | `5173` | `8080` |

### Redes e Volumes
- **Desenvolvimento (`docker-compose.yml`)**: rede `kmkc_internal_dev` e volumes `kmkc_pg_data_dev` (dados PostgreSQL) + `kmkc_storage_dev` (PDFs, XMLs e relatórios).
- **Produção (`docker-compose.prod.yml`)**:
  - `kmkc_backend_net` (`internal: true`): isola o PostgreSQL de acesso externo.
  - `kmkc_frontend_net`: conecta apenas `frontend` (Nginx unprivileged na porta `8080`) e `backend`.
  - Volumes persistentes `kmkc_pg_data_prod` e `kmkc_storage_prod` garantem sobrevivência dos dados na recriação dos containers.
- **Migrações Seguras**: O `scripts/entrypoint.sh` do backend aguarda o `postgres` saudável e adquire um `pg_advisory_lock` antes de rodar `alembic upgrade head`, impedindo corrida concorrente entre réplicas.

---

## 2. Comandos Essenciais de Gerenciamento

> Antes da primeira execução, crie o `.env` a partir do exemplo:
> ```bash
> cp .env.example .env
> ```

### Construir as imagens
```bash
# Desenvolvimento
docker compose build

# Produção
docker compose -f docker-compose.prod.yml build --no-cache
```

### Inicializar todos os serviços
```bash
# Desenvolvimento (foreground ou detached)
docker compose up -d

# Produção
docker compose -f docker-compose.prod.yml up -d
```

### Inicializar serviços individualmente
```bash
docker compose up -d postgres
docker compose up -d backend
docker compose up -d frontend
```

### Parar os containers (mantendo volumes persistentes)
```bash
docker compose stop
# ou em produção:
docker compose -f docker-compose.prod.yml stop
```

### Reiniciar os serviços
```bash
docker compose restart
docker compose restart backend
```

### Visualizar os logs
```bash
docker compose logs -f
docker compose logs -f backend
docker compose logs --tail=100 postgres
```

### Acessar o terminal de um container
```bash
docker compose exec backend sh
docker compose exec postgres psql -U kmkc -d kmkc_notas
docker compose exec frontend sh
```

### Executar migrações do banco de dados
```bash
# Aplicar migrações pendentes
docker compose exec backend alembic upgrade head

# Verificar revisão atual
docker compose exec backend alembic current

# Criar nova migração após alterar models
docker compose exec backend alembic revision --autogenerate -m "descricao_da_alteracao"
```

### Executar testes
```bash
docker compose exec backend pytest -v
```

### Remover containers e redes (preservando os volumes de dados!)
```bash
docker compose down
# ATENÇÃO: só use -v se desejar apagar permanentemente o banco e os PDFs/XMLs:
# docker compose down -v
```

### Realizar limpeza de imagens e recursos não utilizados
```bash
docker image prune -f
docker builder prune -f
docker system prune --volumes=false -f
```

---

## 3. Implantação em Outro Ambiente (Homologação / Produção)

1. Provisione o servidor com Docker Engine e Docker Compose v2.
2. Copie o repositório e configure um `.env` exclusivo do ambiente:
   - Gere uma `JWT_SECRET_KEY` forte (`openssl rand -hex 32`).
   - Defina `POSTGRES_PASSWORD` forte e `SEED_ADMIN_PASSWORD` segura.
   - Ajuste `CORS_ORIGINS` e `FRONTEND_BASE_URL` para o domínio oficial (`https://notas.kmkc.com.br`).
   - Configure variáveis `SMTP_*` para envio real de recuperação de senha.
3. Suba a stack de produção com proxy TLS (Traefik/Caddy/ALB apontando para a porta `8080` do container `frontend`):
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
4. Verifique saúde dos serviços:
   ```bash
   docker compose -f docker-compose.prod.yml ps
   curl -fsS http://localhost:8080/health
   ```
5. Configure backup periódico dos volumes `kmkc_pg_data_prod` (`pg_dump`) e `kmkc_storage_prod`.
