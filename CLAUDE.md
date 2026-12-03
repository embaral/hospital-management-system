# CLAUDE.md

Notes for working on this repo. The README explains what the app does; this file is about how the
code is organized and the rules to keep.

## Layout

- `backend/` Django 5.2 + DRF, Python 3.13. One app, `hospital`.
- `frontend/` Angular 21 with standalone components and signals, Angular Material.
- `docker-compose.yml` runs PostgreSQL, the backend (gunicorn) and the frontend (nginx).

### Backend layers

Each layer only calls the one below it:

| Layer | Where | Notes |
| --- | --- | --- |
| API | `hospital/api/` | views, serializers, `RolePermission`, the error format in `exceptions.py`. No business rules. |
| Service | `hospital/services.py` | all the business logic |
| Domain | `hospital/domain/` | plain Python: roles and permissions, validators, domain exceptions |
| Data access | `hospital/data_access.py` | every query lives here |
| Models | `hospital/models.py` | encrypted fields come from `hospital/crypto.py` |

### Frontend

- `core/`: auth service (`can(permission)`), interceptor, guards, shared models
- `patients/`: the list (`patients.store.ts` keeps the cache and retries), the patient page (one
  component per card) and the add/edit form
- `shared/`: `Card`, `Icon`, `ConfirmDialog`
- Colors and spacing are CSS variables in `styles.scss`.

## Commands

```bash
docker compose up --build                      # everything, http://localhost:4200

cd backend
pytest                                         # 101 tests, SQLite unless POSTGRES_DB is set
ruff check .
python manage.py makemigrations --check        # must report no changes

cd frontend
npm test                                       # Vitest
npm run lint                                   # ESLint
npm run build
npm run e2e                                    # Playwright, needs docker compose up
```

The backend needs Python 3.13. Without it, run the backend tests inside the image
(`docker compose run --rm backend ...`).

## Rules to keep

- **Every change goes through a service.** The service checks the rule, saves the change and its
  `TimelineEvent` in one transaction, and calls `_audit_after_commit` so the audit line is only
  written if the transaction commits.
- **Audit and log lines carry ids only.** Never log names, national IDs, diagnoses, drug details,
  passwords, tokens or keys.
- **Discharged patients are hidden, not deleted.** Queries for patients in the hospital go through
  `_in_hospital()` in `data_access.py`. Only `purge_discharged` deletes rows.
- **Encrypted columns can't be filtered or sorted in SQL.** Look up a national ID with
  `blind_index()` on `national_id_hash`, and sort in Python. A new sensitive text column should use
  `EncryptedTextField`, with a migration that encrypts existing rows.
- **Permissions, not roles.** Code checks a `Permission`. What each role may do is only in
  `ROLE_PERMISSIONS` in `domain/roles.py`.
- **Errors** are raised as domain exceptions (`ValidationError` → 422, `ConflictError` → 409,
  `NotFoundError` → 404) and the API turns them into `{"error": {code, message, details,
  request_id}}`.
- **The patient list delay is on purpose** (`PATIENT_LIST_DELAY_MS`). Don't remove it; the frontend
  is built around it.
- Hiding a button in the frontend is only for the user. The backend is what enforces permissions.

## Adding an endpoint

1. If it's a new kind of action, add a `Permission` and give it to roles in `ROLE_PERMISSIONS`.
2. Add the logic as a service method (transaction, timeline event, audit after commit) and any
   queries in `data_access.py`.
3. Add a view that subclasses `ProtectedView` with `required_permissions = {"POST": ...}` per
   method, a serializer, and the URL in `api/urls.py`.
4. Tests: the rule in `test_services.py`, and the allowed and forbidden roles in `test_api.py`.
5. Frontend: the call in `patients/patient-api.ts`, the button shown with `auth.can(...)`, and a
   spec that clicks it.

## Git

- Small branches named `feature/...`, `fix/...`, `chore/...` or `docs/...`, merged to `main` with a
  pull request.
- Commit messages: `type(scope): what changed`, for example `feat(backend): ...`,
  `fix(frontend): ...`, `docs: ...`.
