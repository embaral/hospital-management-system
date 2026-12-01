# Hospital Management System

Internal hospital management system: a Django REST API and an Angular frontend
that let staff view patients, track vitals, medications and doctor visits, and
act on that data according to their role.

> Work in progress. Full documentation (architecture, API usage, DB choice,
> screenshots) will be added at the end.

## Quick start

```bash
cp .env.example .env        # optional, every value has a default
docker compose up --build
```

- API health: http://localhost:8000/api/health
- API docs (Swagger): http://localhost:8000/api/docs

## Demo users

| Username | Password | Role |
| --- | --- | --- |
| dr_house | doctor123 | Doctor |
| nurse_joy | nurse123 | Nurse |
| pam_beesly | secretary123 | Secretary |

## Running the backend tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```
