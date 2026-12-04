# Demo script — 2 minutes

## Setup

- Use the seeded responder and viewer accounts.
- Have a small synthetic text file ready as evidence.
- Do not show real customer data or credentials.

## Script

### 0:00–0:15 — Context

“This is Sentinel, a small incident-response case manager. It covers the timeline, runbook,
evidence hash, postmortem, RBAC, and audit.”

### 0:15–0:40 — Open the incident

- Sign in as the responder.
- Open the seeded high-severity incident.
- Point out the summary, owner, severity, and status.

### 0:40–1:05 — Timeline and runbook

- Add a timeline event: “Isolated the instance and preserved logs.”
- Mark the containment runbook step done.
- Say: “The timeline is the story; the runbook is the checklist. They are separate on purpose.”

### 1:05–1:30 — Evidence hash

- Upload the synthetic file.
- Show the SHA-256 digest.
- Say: “The bytes are hashed and discarded. To verify later, hash the original again and
  compare. This is integrity metadata, not a full evidence store.”

### 1:30–1:50 — Postmortem

- Fill in root cause and impact.
- Set status to **closed**.
- Show the closed timestamp.

### 1:50–2:00 — Viewer and audit

- Sign in as the viewer; show that the case is visible but read-only.
- Sign back in as the responder and open **Audit**.
- Close: “RBAC and audit are part of the workflow, not an afterthought.”

## Interview talking points

- Difference between a timeline and an audit log.
- Why evidence needs a hash and a trustworthy original.
- How RBAC is enforced server-side.
- Why uploads are size-limited and never executed.
- What changes before this is production-ready: S3 Object Lock, MFA, rate limiting, tenant
  isolation.
