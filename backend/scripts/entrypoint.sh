#!/bin/sh
set -eu

echo "[KMKC] Aguardando PostgreSQL e executando migrações Alembic com advisory lock..."

python - <<'PY'
import asyncio
import sys
import asyncpg
from app.core.config import get_settings

async def wait_and_lock_check():
    settings = get_settings()
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    for attempt in range(30):
        try:
            conn = await asyncpg.connect(dsn)
            await conn.close()
            print("[KMKC] PostgreSQL disponível.")
            return
        except Exception as exc:
            print(f"[KMKC] Tentativa {attempt + 1}/30 aguardando banco: {exc}")
            await asyncio.sleep(2)
    print("[KMKC] Falha ao conectar ao PostgreSQL.", file=sys.stderr)
    sys.exit(1)

asyncio.run(wait_and_lock_check())
PY

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    python - <<'PY'
import asyncio
import os
import subprocess
import sys
import asyncpg
from app.core.config import get_settings

async def run_with_lock():
    settings = get_settings()
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(dsn)
    lock_id = 918273645
    try:
        await conn.execute("SELECT pg_advisory_lock($1)", lock_id)
        print("[KMKC] Advisory lock adquirido. Rodando alembic upgrade head...")
        subprocess.run(["alembic", "upgrade", "head"], check=True)
        if os.environ.get("RUN_SEED", "true").lower() == "true":
            print("[KMKC] Executando seed inicial idempotente...")
            subprocess.run(["python", "-m", "scripts.seed"], check=True)
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", lock_id)
        await conn.close()

try:
    asyncio.run(run_with_lock())
except subprocess.CalledProcessError as exc:
    sys.exit(exc.returncode)
PY
fi

exec "$@"
