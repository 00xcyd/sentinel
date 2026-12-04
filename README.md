# Sentinel

A small incident-response case manager: timeline, runbook checklist, evidence hashes,
postmortem, RBAC, and an audit log. FastAPI + Jinja + SQLite/PostgreSQL.

> **Demo only.** Use synthetic incidents. Evidence files are hashed and discarded; this is a
> hash registry, not a production evidence store.

## Why this project exists

Incident response is more than a chat thread. Sentinel models the parts a responder actually
needs:

- a **timeline** of what happened,
- a **runbook** with containment/eradication/recovery/review steps,
- **evidence metadata** with a SHA-256 digest,
- a **postmortem** with root cause and impact,
- **RBAC** so a viewer cannot change the case,
- an **audit log** of every action.

## Features

- Responder/admin and viewer roles.
- Incident list, create, detail.
- Timeline events with timestamps and actors.
- Four-phase runbook with toggleable items.
- Evidence upload: size-limited, SHA-256 recorded, bytes discarded.
- Postmortem fields and status transitions, including close time.
- Audit log for login, incident, timeline, runbook, evidence, and postmortem actions.
- Argon2 passwords, signed HttpOnly session cookie, CSRF, CSP, security headers.
- SQLite for local demos; PostgreSQL via Docker Compose.

## Quick start

```bash
cp .env.example .env
# Set SECRET_KEY, RESPONDER_PASSWORD, VIEWER_PASSWORD
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8082
```

Open <http://127.0.0.1:8082> and sign in with `RESPONDER_EMAIL` / `RESPONDER_PASSWORD`
from `.env`. The viewer account is `VIEWER_*`.

The first startup seeds a sample high-severity incident with a timeline event and runbook.

## Demo flow

1. Sign in as the responder.
2. Open the seeded incident.
3. Add a timeline event.
4. Mark a runbook step done.
5. Upload a small text file as evidence.
6. Show the SHA-256 digest and the “bytes discarded” note.
7. Fill in root cause/impact and set status to **closed**.
8. Sign in as the viewer; the case is visible but read-only.
9. Open **Audit** as the responder and show the action trail.

## Evidence integrity

The upload route:

1. reads the file with a 5 MB limit,
2. computes `sha256(file_bytes)`,
3. stores filename, content type, size, digest, notes, uploader, timestamp,
4. discards the bytes.

To verify later, hash the original file again and compare. This proves integrity **only if**
the original is preserved somewhere trustworthy. A production design would store the evidence
in S3 with Object Lock/versioning and a restricted retention policy.

## Security controls

| Control | Implementation |
|---|---|
| Authentication | Argon2 password hashing, signed session cookie |
| RBAC | Responder/admin can write; viewer is read-only |
| CSRF | Per-session token on every POST |
| Evidence | 5 MB limit, SHA-256, bytes discarded, no execution |
| Audit | Login, incident, timeline, runbook, evidence, postmortem |
| XSS | Jinja autoescape, CSP, no user HTML |
| SQL injection | SQLAlchemy parameterised queries |
| Transport | Secure cookie + HSTS in production |
| Secrets | `.env` local, git-ignored |

See [`docs/threat-model.md`](docs/threat-model.md).

## Docker Compose

```bash
docker compose up --build
```

Postgres is exposed on host port `5436`; the app listens on `8082`.

## Tests

```bash
uv run pytest
uv run ruff check .
uv run pip-audit
```

Coverage includes:

- viewer cannot create incidents, add timeline events, or upload evidence,
- responder can create and close an incident,
- four runbook items are created,
- evidence SHA-256 matches the uploaded bytes,
- login and audit page.

## Roadmap

- Team/tenant isolation with per-team incident access.
- S3 evidence storage with Object Lock and presigned downloads.
- Rate limiting and MFA.
- Postmortem Markdown export.
- Metrics: time to acknowledge, time to close.
- Slack/email notification on new critical incidents.

## Disclaimer

Sentinel is a learning project, not a production incident-response platform. Use synthetic
data only. Do not upload real customer data, credentials, or personal information.
