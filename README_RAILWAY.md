# Nexora Cloud — Railway Deployment

## Stack
The control panel runs on Python/Flask. Project presets are limited to Python and Node.js. The app must not be treated as a secure multi-tenant execution sandbox.

## Railway setup
1. Create a Railway project from this repository and add a persistent volume mounted at `/app/data`.
2. Set `DATA_DIR=/app/data`.
3. Add a unique random `SECRET_KEY` (at least 32 random bytes) and strong `ADMIN_USERNAME` / `ADMIN_PASSWORD` variables. Keep secrets out of source control.
4. Do not set an execution override: tenant code execution is hard-disabled in this shared-service build. Registration, authentication and project/file management work; tenant process start/restart, in-process Python imports, dependency installation, arbitrary shell commands, project website/tunnel exposure, and archive extraction are intentionally disabled.
5. Deploy and verify `/healthz`, `/`, `/login`, and `/register`.

## Important security boundary
The original application starts uploaded Python/Node processes and installs user-supplied dependencies on the same service host. Railway documents services as containers and volumes as mounted persistent storage; neither fact alone gives each project a separate security boundary. Do not set `ALLOW_UNSAFE_CODE_EXECUTION=1` for public users: arbitrary uploaded code may read service environment secrets and access other data. Safe execution requires a separate isolated worker with per-project containers/microVMs, non-root identities, strict CPU/memory/PID/network limits, read-only base filesystem, short-lived credentials, no access to control-plane secrets, and separately scoped storage. A Railway volume is persistent storage, not an isolation boundary.

This defensive revision also rejects arbitrary shell commands, applies real-path-based project containment to file operations, blocks cross-owner project IDs, restricts mutation requests to the same origin, and does not unpack uploaded archives. Uploaded ZIP/TAR files remain stored but are not extracted. Uploaded website content is not served from the panel origin and no tunnel can expose shared-service ports. These controls reduce application-layer exposure but do not turn a shared Railway process into an OS sandbox.

## Data
`users.json` is intentionally excluded from the source bundle. Migrate existing user records privately into persistent storage/database; never commit account data or plaintext credentials. New passwords are stored as Werkzeug hashes; legacy plaintext records are upgraded to hashes when loaded. Back up old `/app/data` privately before replacing a deployment.

## Security notes
- HTTPS/session cookie protections are enabled in Railway production.
- Password login is rate-limited per source IP in-process; audit events go to `login_audit.jsonl`. Admin view: `/admin/login-logs`.
- Multiple replicas require a shared database, rate-limit store and centralized logs. Local JSON files are suitable only for a single instance.
- These are application hardening measures, not a guarantee that compromise is impossible. Conduct an independent security review before public launch.

## Local isolation smoke test
Install the dependencies in a disposable development environment, then run `python3 security_smoke_test.py` from the project directory. The script creates a fresh temporary `DATA_DIR` with two synthetic users and marker files, then checks own-project reads, cross-user denial, `../` traversal, symlink escape, anonymous access, and disabled shell/code/archive-extraction endpoints. It cleans up the temporary data on exit and does not start tenant programs or connect to Railway.

Expected result: all six tests report `ok` (the symlink case may be skipped on platforms that do not permit creating symlinks). These tests verify application authorization/path handling only; they do not prove OS/container isolation or prove that a Railway service cannot be compromised. Python/Node project execution remains disabled in this build until a separate isolated runner is deployed.
