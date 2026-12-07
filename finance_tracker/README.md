# Pennywise - Python Personal Finance Tracker

A Flask web app for recording income and expenses, understanding monthly spending, and comparing spending with a budget. Amounts use INR and are stored as integer paise to avoid floating-point rounding errors.

## Run locally (Windows PowerShell)

Requires Python 3.11 or newer. Run these commands inside the extracted `finance_tracker` folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python -m flask --app app:create_app init-db
.\.venv\Scripts\python app.py
```

Open http://127.0.0.1:5000 and create an account. No default account or sample financial data is installed. Stop with Ctrl+C. On macOS/Linux use `.venv/bin/python` instead of the Windows Python path. Bootstrap and Chart.js load from pinned CDN URLs, so charts and Bootstrap styles require internet; local CSS, forms, tables, and text summaries remain usable without them.

## Features

- Register, sign in, and sign out with Flask-Login and hashed passwords.
- Add, view, edit, and delete income and expense transactions.
- Ten categories, date range and type filters, and date/amount sorting.
- Monthly income, expenses, net savings, and category totals.
- Chart.js doughnut category chart and monthly spending line chart, with text equivalents.
- Monthly spending budget and remaining/overspent amount.
- CSV export respecting table filters, with spreadsheet formula protection.
- Responsive Bootstrap interface, validation, flash messages, CSRF protection, owner checks, environment configuration, database error handling, and Flask-Migrate integration.

## How to use

1. Register with your email and a password of at least 10 characters.
2. Add a transaction, choose income/expense, enter a positive amount, category, date, and description.
3. Select a summary month to inspect its income, expenses, savings, categories, and budget.
4. Apply table filters or sorting, edit a record, or delete it after confirming.
5. Export the filtered records as CSV.

The monthly cards, category chart, and budget use the selected summary month. The line chart covers all recorded expense months (months without transactions are omitted). Table filters apply only to the table and CSV. A transaction amount is always positive; the type controls whether it counts as income or an expense. Budget is an overall monthly expense limit, not an income target.

## Structure

```text
app.py                 Factory, SQLAlchemy models, authentication and routes
templates/             Base, authentication, dashboard, editor, error pages
static/                Responsive CSS and Chart.js integration
tests/test_app.py      Integration tests using an isolated in-memory database
migrations/            Initial schema and Alembic migration environment
requirements.txt       Runtime dependencies
.env.example           Configuration example (no real secrets)
render.yaml / Procfile Deployment configuration
SUBMISSION.md          Brief mapping, validation, and demonstration checklist
```

SQLite data lives in `instance/finance.db`. Back up this file while the app is stopped. Keep `.env`, `instance/`, and your database out of source control. A local secret is generated in `instance/.secret_key` if no SECRET_KEY is configured. Set a strong SECRET_KEY in `.env`; production mode requires it. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"`.

## Tests

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

Tests exercise exact monetary totals, CRUD, authentication, CSRF, invalid inputs, date/category filters, sorting, export safety, budgets, and cross-account privacy.

## Database migrations

For a fresh migration-managed database, run `python -m flask --app app:create_app db upgrade` instead of `init-db`. If `init-db` already created the same schema, run `db stamp head` once before future upgrades. After model changes, use `db migrate -m "Describe change"`, review the generated migration, then `db upgrade`. Do not run `init-db` as a schema-upgrade mechanism: it only creates missing tables.

## Deployment

The included Render blueprint uses a paid persistent disk for SQLite. Create a repository with this folder as its root, connect it to Render, and select the blueprint. It installs requirements, creates missing tables, and serves the app with Gunicorn. Set APP_ENV=production and use HTTPS so secure session cookies work. For schema changes, back up the database and run reviewed migrations before starting the new version. Use one web instance with this SQLite disk. Procfile supports a Linux host with PORT set; provide a persistent SQLite database location through DATABASE_URL.

Hosting has not been provisioned or live-tested. The package is ready for local demonstration and deployment setup; no live URL is claimed. Before public internet use, add login rate limiting and password recovery, and review deployment security, backups, and monitoring. Email recovery, recurring transactions, and PostgreSQL are optional extensions in the brief and are not implemented.
