# Threat model

## Assets

- Incident details, timeline, and postmortem.
- Evidence metadata and SHA-256 digests.
- Session cookies and password hashes.
- Audit log integrity.
- The private response notes in an incident.

## Actors

- **Responder/admin:** can create and modify incidents.
- **Viewer:** read-only access.
- **Attacker:** tries to modify a case, forge evidence, or take over a session.

## Threats and mitigations

| Threat | Impact | Mitigation |
|---|---|---|
| Unauthorized case changes | False timeline/postmortem | `require_responder` on every write route |
| Viewer privilege escalation | Read-only user changes evidence | Role check; no client-side-only control |
| Evidence tampering | Wrong conclusions | SHA-256 stored; original must be preserved separately |
| Malicious upload | RCE, disk exhaustion | 5 MB limit, bytes discarded, no execution, metadata only |
| CSRF | Unwanted incident changes | Per-session CSRF token on every POST |
| Session theft | Responder takeover | HttpOnly cookie, SameSite=Lax, Secure + HSTS in production |
| XSS | Session theft/UI manipulation | Jinja autoescape, CSP, no user HTML |
| SQL injection | Data disclosure/tampering | SQLAlchemy parameterised queries |
| Audit tampering | Lost accountability | Append-only app behavior; future hash chain/WORM |
| Secret leakage | Unauthorized access | `.env` git-ignored; no secrets in templates |

## Residual risks

- No MFA on the app login.
- No rate limiting.
- No team/tenant isolation; all users see all incidents.
- Evidence is hash-only; the original bytes are not stored.
- No S3 Object Lock or WORM retention.
- No cryptographic chain over the audit log.
- SQLite is a local demo; production should use Postgres with a restricted DB user.

## Out of scope

- Multi-tenant organizations.
- Real malware analysis or sandbox detonation.
- Compliance certification (NIST/SOC 2).
- Automated containment actions against AWS.
