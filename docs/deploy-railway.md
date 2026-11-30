# Deploy on Railway (hosted demo)

For the hackathon demo. Railway has no India region (the nearest is Singapore), so use this for the
Sandbox demo only; real owners' data belongs on the India-region VPS (`docs/deploy.md`).

## What runs

| Railway service | Source | Start | Notes |
| --- | --- | --- | --- |
| `app` | this repository, root `Dockerfile` | the image's CMD | Web app at `/`, API at `/api` (`app.serve`). Migrates on start; loads the Sandbox demo into an empty database when `DEMO_SEED=true`. Public domain. Healthcheck `/health`. |
| `worker` | same repository and Dockerfile | `arq app.worker.WorkerSettings` | Background jobs and monthly / hourly crons. No public domain. |
| `Postgres` | Railway database | | Gives `DATABASE_URL` (`postgresql://…` is converted to psycopg automatically). |
| `Redis` | Railway database | | Gives `REDIS_URL`. |

## Variables (app and worker)

| Variable | Value |
| --- | --- |
| `APP_ENV` | `production` (the app refuses unsafe secrets) |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
| `REDIS_URL` | `${{Redis.REDIS_URL}}` |
| `PUBLIC_BASE_URL` | `https://<the app's Railway domain>` |
| `SECRET_KEY` | 48+ random characters |
| `FIELD_ENCRYPTION_KEY` | base64 of 32 random bytes |
| `PASSPORT_SIGNING_KEY` | base64 of 32 random bytes |
| `METRICS_TOKEN` | random; needed in production for `/api/metrics` |
| `DEMO_SEED` | `true` on `app` only, for the demo shops |
| `STORAGE_PROVIDER` | `db` on both services: the app and the worker run on separate machines with no shared disk, so photos go into PostgreSQL (encrypted, deleted after reading). With `local` the worker never sees the photo and every ledger read fails |

Generate the random values with:

```bash
python3 -c "import base64,os,secrets; print('SECRET_KEY='+secrets.token_urlsafe(48)); print('FIELD_ENCRYPTION_KEY='+base64.b64encode(os.urandom(32)).decode()); print('PASSPORT_SIGNING_KEY='+base64.b64encode(os.urandom(32)).decode()); print('METRICS_TOKEN='+secrets.token_urlsafe(32))"
```

The worker needs the same `SECRET_KEY`, `FIELD_ENCRYPTION_KEY` and `PASSPORT_SIGNING_KEY` as the
app, or it cannot read the data the app writes.

## Real AI (optional)

Add `SARVAM_API_KEY`, `ANTHROPIC_API_KEY` and `FALLBACK_AI_VENDOR=anthropic` to both services. Everything
else (Account Aggregator, ₹1 proof, WhatsApp, KYC) stays in labelled Sandbox until its keys are added.
The demo shops always use mocks, so their bands stay B, B, C.

## After the first deploy

- Open the domain: the Welcome screen loads, with the yellow Sandbox badge.
- `https://<domain>/api/ready` returns `{"status": "ready"}` (database and Redis reachable).
- The app's deploy log prints the demo shops and the fraud-scene replay link (`/confirm/<token>`).
- Log in as 90000 00001, PIN 4826 (the OTP is shown on screen in Sandbox).
