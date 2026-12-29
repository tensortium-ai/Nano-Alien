# Local Overlord stack

The repository root `compose.yaml` starts PostgreSQL, Redis, a local MQTT broker,
a one-shot schema migration job, and the Overlord API.

## Start

1. Copy `.env.example` to `.env`.
2. Replace the admin token and rate-limit secret with independent random values.
   The example PostgreSQL password is for local development only.
3. Run `docker compose up --build`.
4. Check `http://127.0.0.1:8000/healthz` and
   `http://127.0.0.1:8000/v1/overlord/status`.

The API is bound to loopback by default. PostgreSQL and Redis are not published
to the host. MQTT is also loopback-only; the supplied Mosquitto configuration
allows anonymous connections and is strictly for local development.

## Migrations

The `migrate` service runs `python -m app.migrate` before the API starts.
Migrations are applied in numeric filename order inside a transaction while
holding a PostgreSQL transaction-scoped advisory lock. The runner records a
SHA-256 checksum for each applied migration and refuses to continue if an
already-applied migration has been edited. Add a new, higher-numbered SQL file
instead of modifying an applied migration.

To rerun migrations manually:

```sh
docker compose run --rm migrate
```

## Rate-limit maintenance

The API's fixed-window enrollment limits create short-lived PostgreSQL rows.
Schedule the maintenance command hourly on the host (or in a dedicated
operations container):

```sh
docker compose run --rm --no-deps \
  -e DATABASE_URL='postgresql://nano_alien:YOUR_PASSWORD@postgres:5432/nano_alien' \
  overlord-api python -m app.maintenance
```

The command uses the API image, which includes the maintenance module. Configure
retention and batch size with `NANO_ALIEN_RATE_LIMIT_RETENTION_HOURS` and
`NANO_ALIEN_MAINTENANCE_BATCH_SIZE` as needed.

## Production boundary

This compose stack is a development baseline, not a production deployment.
Before exposing it beyond a trusted host, configure TLS/reverse proxying,
non-anonymous MQTT authentication and ACLs, managed secrets, backups and restore
tests, network policy, monitoring, and a trusted-proxy strategy. Do not reuse
the example credentials. Redis and MQTT are included as infrastructure
primitives; the current API does not yet depend on them.


## PostgreSQL migration verification

The Overlord API CI job starts a disposable PostgreSQL 16 service and runs the complete migration set against an isolated schema. It verifies first application, idempotent re-application, core schema creation, a representative database constraint, and refusal to modify an already-applied migration. Local unit-test runs skip these integration checks unless `TEST_DATABASE_URL` points to a disposable PostgreSQL database.
