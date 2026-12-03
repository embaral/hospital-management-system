# Hospital Management System

An internal tool for hospital staff. Doctors, nurses and secretaries see the patients in every ward,
open a patient's page with their vitals, prescriptions and a timeline of everything that happened,
and act on it according to their role.

- **Backend:** Python 3.13, Django 5.2 + Django REST Framework, JWT auth, PostgreSQL 17
- **Frontend:** Angular 21 + Angular Material
- **Run:** one `docker compose up`

![Patient page](docs/screenshots/patient-page-doctor.png)

## Contents

- [Run it](#run-it)
- [Architecture](#architecture)
- [Database: why PostgreSQL](#database-why-postgresql)
- [Roles](#roles)
- [The slow patient list](#the-slow-patient-list)
- [Patient data: discharge and encryption](#patient-data-discharge-and-encryption)
- [Logging](#logging)
- [API](#api)
- [Example usage](#example-usage)
- [Screenshots](#screenshots)
- [Tests](#tests)
- [Decisions and assumptions](#decisions-and-assumptions)
- [Production notes](#production-notes)

## Run it

You need Docker.

```bash
git clone https://github.com/embaral/hospital-management-system.git
cd hospital-management-system
docker compose up --build
```

| What | Where |
| --- | --- |
| App | http://localhost:4200 |
| API | http://localhost:8000/api/v1 |
| Health check | http://localhost:8000/api/health |

On start the backend runs the migrations and seeds the database (4 wards, 14 patients and their
history). Seeding is skipped if there's already data. To start over with fresh data:

```bash
docker compose exec backend python manage.py seed --reset
```

Settings are in `.env.example`. Every value has a working default, so copying it to `.env` is optional.
The ones you might want to change:

| Variable | Default | |
| --- | --- | --- |
| `PATIENT_LIST_DELAY_MS` | `3000` | delay added to the patient list endpoint |
| `PATIENT_LIST_FAILURE_RATE` | `0` | 0–1, share of patient list requests that fail with 503 (to see the error state) |
| `JWT_ACCESS_MINUTES` | `60` | how long a login is valid |
| `LOGIN_RATE_LIMIT` | `10/minute` | login attempts allowed per IP; more get `429` |
| `LOG_LEVEL` | `INFO` | |

### Demo users

| Username | Password | Role |
| --- | --- | --- |
| `dr_house` | `doctor123` | Doctor |
| `nurse_joy` | `nurse123` | Nurse |
| `pam_beesly` | `secretary123` | Secretary |

The login page also has a button for each of them.

### Without Docker

Backend, with Python 3.13 (uses SQLite when `POSTGRES_DB` isn't set):

```bash
cd backend
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed
python manage.py runserver        # http://localhost:8000
```

Frontend, in another terminal (`/api` is proxied to the backend on port 8000):

```bash
cd frontend
npm ci
npm start                         # http://localhost:4200
```

## Architecture

```mermaid
flowchart LR
    browser([Browser]) --> nginx

    subgraph frontend [frontend container :4200]
        nginx[nginx] --> angular[Angular app]
    end

    nginx -- "/api/* with JWT" --> api

    subgraph backend [backend container :8000, gunicorn]
        api["API layer<br/>views, serializers, permissions"] --> services["Service layer<br/>services.py"]
        services --> domain["Domain<br/>roles, validators"]
        services --> data["Data access<br/>data_access.py"]
    end

    data --> db[("PostgreSQL 17<br/>db container")]
    services -. "JSON log lines" .-> stdout[[stdout]]
```

The Angular app is built into static files and served by nginx, which also forwards `/api/` to the
backend, so the browser only ever talks to one origin.

### Backend layers

Each layer only calls the one below it.

| Layer | Where | What it does |
| --- | --- | --- |
| API | `hospital/api/` | URLs, request/response shapes (serializers), auth and permission checks, the error format. No business rules. |
| Service | `hospital/services.py` | The business logic: what happens when a doctor prescribes, a nurse gives a medication, a secretary adds a patient. Every change and its timeline event are saved in one transaction, and the audit log is written once it commits. |
| Domain | `hospital/domain/` | Plain Python without Django: the roles and what each may do, and validation rules (national ID, vitals ranges, age). |
| Data access | `hospital/data_access.py` | All the database queries. Services never build queries themselves. |
| Models | `hospital/models.py` | The tables. |

A few places where the SOLID principles are worth it:

- **Roles are data, not `if` statements.** `domain/roles.py` maps each role to a set of permissions,
  and each view declares the permission it needs per HTTP method. Giving nurses a new ability is a
  one-line change in that map.
- **One job per class.** Each service handles one area (patients, vitals, medications, visits), and
  each data-access class handles one table group.
- **Services get their data access injected** (with defaults), so the logic can be tested without
  caring how the data is stored.

### Frontend

| Part | Where |
| --- | --- |
| Login, token storage, the `Authorization` header, logging out on 401 | `core/auth.service.ts`, `core/auth.interceptor.ts` |
| Route guards (logged in, has a permission) | `core/auth.guard.ts` |
| Patient list, its cache, retries and loading states | `patients/patients.store.ts`, `patients/patient-list/` |
| Patient page: one component per card (personal info, admission, diagnosis, latest vitals, prescriptions, timeline) | `patients/patient-detail/` |
| Add / edit patient form | `patients/patient-form/` |
| Shared `Card`, `Icon` and `ConfirmDialog` components | `shared/` |
| Colors, spacing and the Material theme, all as CSS variables | `styles.scss` |

The app uses standalone components, signals and lazy-loaded routes. Buttons a role can't use are
hidden, but the backend is what actually enforces permissions.

## Database: why PostgreSQL

The data here is relational by nature. A ward has patients; a patient has vitals, prescriptions,
visits and a timeline; a prescription has the times it was given; and almost every row points at
the staff member who did it. The screens read that data together (a ward with its patients and
their last vitals time, a patient with their latest vitals and prescriptions), which is what joins
and foreign keys are for.

What PostgreSQL gives this project:

- **Transactions.** Prescribing a medication writes the prescription and its timeline event
  together. If one fails, neither is saved, so the timeline can't drift from the real data.
- **Constraints in the database.** A national ID is unique among the patients in the hospital; a
  patient's ward must exist. The database enforces these even if the code has a bug.
- **Flexible where it helps.** Timeline events keep their details in a `JSONField` (for example the
  previous and new diagnosis), so new event types don't need new columns.
- **A partial unique index** (`UNIQUE ... WHERE discharged_at IS NULL`), which lets a discharged
  patient come back with the same national ID.
- **Indexes for the main screens**: patients by ward, and vitals and timeline events by patient,
  newest first.
- It's the database Django supports best, and it's easy to run in Docker.

The alternative I considered was MongoDB, storing each patient as one document with everything
inside it. That makes the patient page a single read, but the ward overview, the per-staff
history and keeping the timeline consistent with the records would all be extra work. Locally and
in the tests the backend falls back to SQLite, so you can run it without Docker.

```mermaid
erDiagram
    WARD ||--o{ PATIENT : has
    PATIENT ||--o{ VITALS : has
    PATIENT ||--o{ PRESCRIPTION : has
    PRESCRIPTION ||--o{ MEDICATION_ADMINISTRATION : "given as"
    PATIENT ||--o{ VISIT : has
    PATIENT ||--o{ TIMELINE_EVENT : has
    USER ||--o{ TIMELINE_EVENT : "did"
```

## Roles

| | Doctor | Nurse | Secretary |
| --- | :---: | :---: | :---: |
| See patients, their page and timeline | ✓ | ✓ | ✓ |
| Prescribe a medication | ✓ | | |
| Mark a medication as given | ✓ | ✓ | |
| Record vitals | ✓ | ✓ | |
| Change the diagnosis | ✓ | | |
| Record a doctor's visit | ✓ | | |
| Add, edit and discharge patients | | | ✓ |

A request without a valid token gets `401`. A request for something your role can't do gets `403`,
and is logged. Login is limited to 10 attempts per minute from one IP, to slow down password
guessing; after that it answers `429` until the minute is over.

## The slow patient list

`GET /api/v1/patients` sleeps for `PATIENT_LIST_DELAY_MS` (3 seconds by default) before answering,
like a heavy overview query would. With `PATIENT_LIST_FAILURE_RATE` it can also fail with a 503
some of the time.

How the app deals with it:

- **The first load shows placeholder cards right away.** After 2 seconds a message says that
  loading the wards can take a few seconds.
- **Coming back to the list doesn't wait.** The list is kept in memory, so it shows instantly
  while a fresh copy loads in the background ("Updating…").
- **Temporary errors are retried**: a timeout, no connection, or a 5xx gets 2 retries, waiting 1s
  and then 2s. A 403 isn't retried, because it won't fix itself.
- **It gives up after 10 seconds** instead of loading forever.
- **When it fails, you still see something.** If there's an older list it stays on screen with
  "Couldn't refresh the list. Showing data from 14:05" and a Try again button. On a first load
  that fails there's an error card with Try again.
- **The rest of the app isn't blocked.** Patient pages use their own endpoints. On the server,
  gunicorn runs 2 workers × 4 threads, so a sleeping list request doesn't hold up anyone else.

![Loading the list](docs/screenshots/patient-list-loading.png)

## Patient data: discharge and encryption

### Discharging instead of deleting

Medical records have to be kept, so the secretary's **Discharge** doesn't delete anything. It
sets `discharged_at` and `discharged_by` on the patient and adds a "Discharged" event to their
timeline. From then on the patient isn't on the ward lists, their page answers `404`, and nothing
can be added to them, but all their records stay in the database.

If the same person is admitted again, the secretary adds them as a new patient with the same
national ID. That's a new admission with its own timeline; the old one stays as it was.

Records are kept until they're purged on purpose. This command permanently deletes patients
discharged more than N days ago, with everything about them (each one is written to the audit
log):

```bash
docker compose exec backend python manage.py purge_discharged --older-than-days 2555   # about 7 years
```

How long to keep records is a legal decision, so the command takes the number of days instead of
having one built in. In production it would run on a schedule.

### Encryption

Identifying and medical text is encrypted in the database with Fernet (AES with an HMAC), in
`hospital/crypto.py`:

| Table | Encrypted columns |
| --- | --- |
| Patient | national ID, first and last name, diagnosis |
| Visit | notes |
| Timeline event | summary and details (they repeat diagnoses and drug names) |

Vitals, sex, birth date, ward and medication rows stay plain. On their own they don't say who the
patient is, and the screens filter and sort by them.

- **The app works with plain values.** The model fields encrypt on save and decrypt on read, so
  services, serializers and the API didn't change. A database dump or backup shows only
  `gAAAA…` values.
- **Checking a national ID without decrypting.** Encrypting the same ID twice gives different
  values, so each patient also stores `national_id_hash`, an HMAC of the ID with its own key. The
  "already in the hospital" check and the unique index use the hash.
- **Sorting** by name happens in Python after reading a ward's patients, because the database
  can't sort encrypted text. The lists are small, so this is fine.
- **The keys** (`FIELD_ENCRYPTION_KEYS` and `BLIND_INDEX_KEY`) come from the environment. With Docker
  the backend creates them on the first start and keeps them in their own `keys` volume, not in
  the database. `FIELD_ENCRYPTION_KEYS` can hold several keys, separated by commas: the first one
  encrypts and all of them decrypt, so a key can be rotated without breaking old rows.
- **Upgrading an existing database** is handled by a migration that encrypts the rows already
  there.

> **Don't lose the keys.** Without them the encrypted data can't be read. `docker compose down -v`
> deletes the data and the keys together, which is fine for starting over. Deleting only the
> `keys` volume makes the existing data unreadable.

## Logging

Everything is logged with Python's `logging` module, as one JSON object per line on stdout, so
Docker or any log collector can pick it up and filter by field. Three loggers:

| Logger | Events |
| --- | --- |
| `hospital.audit` | `medication.prescribed`, `medication.administered`, `vitals.recorded`, `diagnosis.changed`, `visit.recorded`, `patient.created`, `patient.updated`, `patient.discharged`, `patient.purged` |
| `hospital.security` | `auth.login.success`, `auth.login.failure`, `auth.permission_denied`, `auth.token_invalid` |
| `hospital.http` | `http.request`: method, path, status and duration for every request |

Every line has the timestamp, level, the event name, and who did it (`user_id`, `role`). It also
has a `request_id`, which ties together all the lines from one request. The same id is sent back
in the `X-Request-ID` header and inside error responses, so a user's error can be found in the
logs. Audit events are written only after the change is saved, so the log never shows something
that was rolled back. Passwords, tokens, encryption keys and patient details are never logged:
audit lines carry only ids, so the logs don't become a second copy of the medical data.

Real lines from `docker compose logs backend`:

```json
{"timestamp": "2026-12-02T14:41:04.945088+00:00", "level": "WARNING", "logger": "hospital.security", "event": "auth.login.failure", "request_id": "8834ba23bb2141868f8088f0c582c59d", "user_id": null, "role": null, "username": "dr_house", "reason": "bad_password", "client_ip": "127.0.0.1"}
{"timestamp": "2026-12-02T14:41:17.580978+00:00", "level": "INFO", "logger": "hospital.audit", "event": "medication.prescribed", "request_id": "ef92e456a77f430f89d6ace3b2f27776", "user_id": 1, "role": "doctor", "patient_id": 1, "prescription_id": 15}
{"timestamp": "2026-12-02T14:41:17.640743+00:00", "level": "INFO", "logger": "hospital.audit", "event": "medication.administered", "request_id": "cc72a44089dd4745b01234939b6e5ada", "user_id": 2, "role": "nurse", "patient_id": 1, "prescription_id": 15, "administration_id": 29}
{"timestamp": "2026-12-02T14:41:17.667604+00:00", "level": "WARNING", "logger": "hospital.security", "event": "auth.permission_denied", "request_id": "01f0b10928584f21b0ee71a448a421a1", "user_id": 2, "role": "nurse", "required_permission": "prescribe", "method": "POST", "path": "/api/v1/patients/1/prescriptions"}
```

To follow only one kind of event:

```bash
docker compose logs -f backend | grep '"logger": "hospital.audit"'
```

## API

All endpoints are under `/api/v1`. Except for login, they need `Authorization: Bearer <token>`.

| Method | Endpoint | Who | |
| --- | --- | --- | --- |
| POST | `/auth/login` | anyone | returns a token and the user with their permissions |
| GET | `/wards` | all roles | |
| GET | `/patients` | all roles | **the slow one**: wards with their patients |
| POST | `/patients` | secretary | add a patient, with an initial diagnosis |
| GET | `/patients/{id}` | all roles | personal info, admission time, diagnosis, latest vitals, prescriptions |
| PATCH | `/patients/{id}` | secretary | update personal info or move ward (not the diagnosis) |
| DELETE | `/patients/{id}` | secretary | discharges the patient; their records are kept |
| PUT | `/patients/{id}/diagnosis` | doctor | |
| GET | `/patients/{id}/timeline?limit=50` | all roles | newest first, `limit` up to 200 |
| POST | `/patients/{id}/vitals` | doctor, nurse | |
| POST | `/patients/{id}/prescriptions` | doctor | |
| POST | `/prescriptions/{id}/administrations` | doctor, nurse | mark as given now |
| POST | `/patients/{id}/visits` | doctor | |

Errors always look the same:

```json
{"error": {"code": "permission_denied", "message": "You do not have permission to perform this action.", "request_id": "01f0b10928584f21b0ee71a448a421a1"}}
```

`code` is one of `invalid_credentials` (401), `not_authenticated` (401), `token_not_valid` (401, an
expired or broken token), `permission_denied` (403),
`not_found` (404), `conflict` (409, for example a national ID already in the hospital),
`validation_error` (422, with `details` per field when there are any), and `throttled` (429, too
many login attempts, with a `Retry-After` header).

### Examples

The ids below are the ones a fresh database gets. After `seed --reset` they change, so take
real ones from `GET /wards` and `GET /patients`.

Log in and keep the token:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username": "dr_house", "password": "doctor123"}' | python3 -c 'import sys, json; print(json.load(sys.stdin)["access_token"])')
```

The patient list (takes about 3 seconds):

```bash
curl -s http://localhost:8000/api/v1/patients -H "Authorization: Bearer $TOKEN"
```

```json
[
  {
    "ward": {"id": 1, "code": "ER", "name": "Emergency"},
    "patients": [
      {"id": 1, "national_id": "113427546", "first_name": "Yossi", "last_name": "Levi", "sex": "M", "age": 53,
       "diagnosis": "Chest pain", "last_vitals_at": "2026-12-01T17:41:01.447753Z"}
    ]
  }
]
```

Record vitals, prescribe, and change the diagnosis (as the doctor):

```bash
curl -s -X POST http://localhost:8000/api/v1/patients/1/vitals \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"heart_rate": 88, "bp_systolic": 128, "bp_diastolic": 82, "temperature_c": 37.1}'

curl -s -X POST http://localhost:8000/api/v1/patients/1/prescriptions \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"drug_name": "Aspirin", "dose": "100 mg", "route": "PO", "frequency": "once daily"}'

curl -s -X PUT http://localhost:8000/api/v1/patients/1/diagnosis \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"diagnosis": "Unstable angina"}'
```

Mark the prescription as given (a nurse can do this too; use the `id` returned when prescribing):

```bash
curl -s -X POST http://localhost:8000/api/v1/prescriptions/15/administrations -H "Authorization: Bearer $TOKEN"
```

The timeline now starts with those actions:

```bash
curl -s "http://localhost:8000/api/v1/patients/1/timeline?limit=3" -H "Authorization: Bearer $TOKEN"
```

```json
[
  {"id": 113, "event_type": "diagnosis_changed", "occurred_at": "2026-12-02T14:41:17.678439Z",
   "summary": "Diagnosis changed to: Unstable angina",
   "actor": {"id": 1, "name": "Gregory House", "role": "doctor"},
   "payload": {"previous": "Chest pain", "current": "Unstable angina"}}
]
```

Add, move and discharge a patient (as the secretary, log in as `pam_beesly` first):

```bash
curl -s -X POST http://localhost:8000/api/v1/patients \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"national_id": "123456782", "first_name": "Dana", "last_name": "Cohen", "sex": "F",
       "birth_date": "1990-04-01", "health_plan": "maccabi", "ward_id": 1, "diagnosis": "Asthma attack"}'

curl -s -X PATCH http://localhost:8000/api/v1/patients/15 \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"ward_id": 2}'

curl -s -X DELETE http://localhost:8000/api/v1/patients/15 -H "Authorization: Bearer $TOKEN"   # 204, discharged
```

The same request as a nurse, or with an impossible value:

```bash
# nurse tries to prescribe -> 403 permission_denied (and an auth.permission_denied log line)
# heart_rate 400 -> 422 {"error": {"code": "validation_error", "message": "Invalid vitals - heart_rate: must be between 20 and 250", ...}}
```

## Example usage

1. Open http://localhost:4200 and click **Doctor**.
2. The patient list loads the 4 wards (about 3 seconds, with placeholder cards meanwhile).
3. Click **Yossi Levi**. His page shows personal info, admission, diagnosis, the latest vitals
   colored against normal ranges, prescriptions and the timeline.
4. Click **Record vitals**, enter values and save. The tiles and the timeline update.
5. Click **Prescribe**, add a medication, then **Mark as given**. Both appear on the timeline;
   use the **Medications** filter to see only them.
6. Click **Change** under Diagnosis and save a new one.
7. Log out and log in as **Nurse**. On the same page you can record vitals and mark medications
   as given, but there's no Prescribe or Change.
8. Log in as **Secretary**. Click **Add patient**, fill in the form and save, which opens the new
   patient's page. **Edit** changes their details or ward; **Discharge** asks for confirmation
   first, then the patient leaves the ward lists.

## Screenshots

| | |
| --- | --- |
| ![Patient list](docs/screenshots/patient-list.png) Patient list, grouped by ward | ![Loading](docs/screenshots/patient-list-loading.png) First load of the slow list |
| ![Doctor](docs/screenshots/patient-page-doctor.png) Patient page as a doctor | ![Nurse](docs/screenshots/patient-page-nurse.png) The same page as a nurse |
| ![New patient](docs/screenshots/new-patient.png) Adding a patient (secretary) | ![Discharge](docs/screenshots/discharge-dialog.png) Discharging asks first |
| ![Login](docs/screenshots/login.png) Login with the demo users | |

## Tests

Backend: 102 tests with pytest, and the ruff linter. They need Python 3.13.

```bash
cd backend
pip install -r requirements-dev.txt
pytest
ruff check .
```

| File | Covers |
| --- | --- |
| `test_domain.py` | the role → permission table, national ID, age, vitals validation |
| `test_services.py` | the business rules: creating and updating patients (names get a capital first letter), discharge and re-admission, purging, diagnosis changes, giving medications, the timeline (order, limit), that every change writes its timeline event and audit log (with ids only) |
| `test_api.py` | login and its rate limit, 401/403 for each role on each endpoint, the error format, the slow endpoint, permission-denied logging, that a discharged patient is gone from the API but kept in the database |
| `test_crypto.py` | the columns hold ciphertext while the app sees plain values, the unique national ID check works on the hash, the app refuses to start without keys outside debug |

Frontend: 15 tests with Vitest, and ESLint. They use the screens the way a user would (type,
click) and check what's sent to the API.

```bash
cd frontend
npm ci
npm test
npm run lint
```

| File | Covers |
| --- | --- |
| `patient-form.spec.ts` | creating a patient; editing one without touching the diagnosis |
| `patient-detail.spec.ts` | discharging only after confirming |
| `diagnosis-form.spec.ts` | changing the diagnosis |
| `prescriptions.spec.ts` | a doctor sees Prescribe and Mark as given, a nurse only Mark as given; a double click records one dose |
| `patients.store.spec.ts` | retrying the slow list on a 503; keeping the old list when a refresh fails |
| `auth.interceptor.spec.ts` | the token is sent; a 401 logs the user out |
| `auth.guard.spec.ts` | pages that need a permission send other roles back to the list |
| `latest-vitals.spec.ts` | a status for adults; for patients under 18, a note instead |

End-to-end: 3 Playwright tests in `frontend/e2e`, one per role, running in a real browser against
the app from `docker compose up`:

- a nurse marks a medication as given and sees it on the timeline
- a doctor prescribes and changes the diagnosis
- a secretary adds a patient, has none of the medical buttons, and discharges them

```bash
cd frontend
npx playwright install chromium   # once
npm run e2e
```

Each run logs in 3 times, so running it several times within a minute hits the login limit.
Wait a minute, or raise `LOGIN_RATE_LIMIT` in `.env`.

## Decisions and assumptions

- **Removing a patient means discharging them.** The assignment says the secretary can delete
  patients, but medical records must be kept, so their records stay and only a purge command
  deletes them, after a retention period (see [Discharging instead of deleting](#discharging-instead-of-deleting)).
- **Admission time is when the patient was added**, since a patient only exists while
  hospitalized. "Days in hospital" counts the admission day as day 1.
- **The secretary also edits patients.** The assignment gives her add and delete; editing the same
  personal details fit with that. The diagnosis is medical, so only a doctor changes it, from the
  patient page, through its own endpoint.
- **Recording a doctor's visit** is a doctor action. The assignment mentions visits on the timeline
  but no role for them.
- **Vitals ranges are for adults** (heart rate 60–100, systolic 90–140, temperature 36.1–37.9).
  For patients under 18 the tiles show the values without a status, with a note saying why.
  That's also why the seed has a Surgery ward instead of Pediatrics.
- **Prescriptions stay active.** Stopping a medication isn't part of the assignment.
- **One token, no refresh.** A login lasts 60 minutes, then you log in again. This is the
  "token-based auth with seeded users" the assignment asks for, not a production login.
- **Names get a capital first letter when saved**, and the rest stays as typed: `mcDonald`
  becomes `McDonald`, `de la Cruz` becomes `De la Cruz`. Changing the other letters would break
  names like McDonald, and saving it (not only showing it) keeps the list sorted correctly.
- **Times are stored in UTC** and shown in the browser's time zone.
- **Encryption wasn't in the assignment**, but this is medical data, so identifiers and medical
  text are encrypted in the database (see [Encryption](#encryption)).

## Production notes

This runs as a local demo. Before real patients, these would change:

- **Settings.** Set `DJANGO_DEBUG=false` and real values for `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`
  and the encryption keys. With debug off, the backend refuses to start with the demo keys.
- **HTTPS everywhere.** nginx serves plain HTTP here and the database connection isn't encrypted.
  Production needs TLS at the load balancer, HSTS, Django's `SECURE_*` settings and
  `sslmode=require` to the database.
- **Keys in a key manager** (KMS or Vault) instead of a Docker volume, and encrypted disks and
  backups on top of the column encryption.
- **Shorter logins.** Logging out only clears the browser, so a token stays valid for its 60
  minutes. Production would use short access tokens with refresh tokens, a logout endpoint that
  blacklists the token, and an idle timeout on shared ward computers.
- **Access by ward or care team.** As the assignment asks, every role sees every patient,
  including the secretary seeing clinical data. A real system would limit access to the
  patient's ward or care team, with logged "break-glass" access for emergencies.
- **Less of the national ID on screen.** The list shows the full ID. It could show only the last
  digits, with the full ID on the patient page.
- **Client IPs in the logs** come from `X-Forwarded-For`, which is only trustworthy when requests
  come through nginx. Port 8000 is published for the API examples above; in production the
  backend shouldn't be reachable directly.
- **A shared cache for the login limit.** Each gunicorn worker counts attempts in its own memory,
  so with 2 workers the real limit is up to twice the setting. Redis would make it exact.
