# TLI Terminierung

Назначение терминов осмотров (Erkundung) и NE4-монтажа для TLI-Technik GmbH. Вместо «TLI Cockpit».
Построено на движке [`laufwise`](https://github.com/dfadeeff/laufwise): каждое действие наружу
проверяется по реальному состоянию до выполнения и после.

- Архитектура: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- Решения: [`docs/adr/`](docs/adr/)

⚠️ В репозиторий не попадают персональные данные: ни выгрузки, ни Excel-списки, ни дампы.
Архив старой системы лежит вне git.

## Lokal starten (Stufe 0)

```bash
docker run -d --name tli-postgres -e POSTGRES_USER=tli -e POSTGRES_PASSWORD=tli -e POSTGRES_DB=tli -p 5433:5432 postgres:16
cd backend && python3.13 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.import_cockpit_archive ~/Documents/TLI_Cockpit_Export_2026-12-07
cd ../frontend && npm install && npm run build
cd ../backend && .venv/bin/uvicorn app.main:app --port 8077   # → http://localhost:8077
```

Frontend-Entwicklung mit Hot Reload: `cd frontend && npm run dev` (Proxy auf :8077).

Tests (brauchen die lokale Datenbank; alles läuft in einer Transaktion, die zurückgerollt wird):
`cd backend && .venv/bin/python -m pytest -q`

Die Uhr (Mail-Leiter, Versand, Tageslinks) läuft **nicht** von selbst, solange Cockpit noch arbeitet –
sonst bekämen Eigentümer Mails doppelt. Einmal von Hand: `.venv/bin/python -m scripts.tick`.
Dauerhaft im Server: `WORKER_AN=true`. Nichts verlässt das System: Mails landen im Postausgang.

Zum Ausprobieren ohne die Archiv-Datenbank zu verändern (der Import verweigert sich, sobald dort eigene
Einträge stehen): `docker exec tli-postgres psql -U tli -d postgres -c "CREATE DATABASE tli_demo TEMPLATE tli"`
und `DATABASE_URL=postgresql+asyncpg://tli:tli@localhost:5433/tli_demo .venv/bin/uvicorn app.main:app --port 8078`.
