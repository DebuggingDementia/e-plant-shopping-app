#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
LOCAL_PGDATA="$PROJECT_ROOT/backend/.local/pgdata"
LOCAL_PGLOG="$PROJECT_ROOT/backend/.local/postgres.log"
mkdir -p "$PROJECT_ROOT/backend/.local"
if [[ ! -f "$LOCAL_PGDATA/PG_VERSION" ]]; then
  initdb -D "$LOCAL_PGDATA" -U paradise --auth=trust --no-instructions
fi
if ! pg_ctl -D "$LOCAL_PGDATA" status >/dev/null 2>&1; then
  pg_ctl -D "$LOCAL_PGDATA" -o '-h 127.0.0.1 -p 55432' -l "$LOCAL_PGLOG" start
fi
if ! psql -h 127.0.0.1 -p 55432 -U paradise -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='paradise_nursery'" | grep -q 1; then
  createdb -h 127.0.0.1 -p 55432 -U paradise paradise_nursery
fi
printf 'PostgreSQL is ready at 127.0.0.1:55432 (database: paradise_nursery).\n'
