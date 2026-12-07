# Project submission

**Project:** Pennywise - Personal Finance Tracker Web App  
**Stack:** Python, Flask, Flask-Login, Flask-SQLAlchemy, Flask-WTF CSRF, Flask-Migrate, SQLite, Jinja/HTML, Bootstrap, CSS, JavaScript, Chart.js.

## Brief interpretation

All four supplied PDFs have the identical SHA-256 digest `5241AB74F266F9A143D6DA1D29CB3D7D7DF7AB718905BB4AB3778B2342B987AB`. Their core feature list and day-by-day plan describe the Flask approach implemented here. Later pages list alternative React/FastAPI learning resources; these are treated as alternatives rather than a requirement for a second implementation. The PDFs do not prescribe a report template, archive name, or submission portal, so the deliverable is a source ZIP, README, tests, and this checklist. Document instructions were used as project requirements, not as authorization to publish externally.

## Required feature mapping

| Brief requirement | Implementation |
| --- | --- |
| Signup/login/logout using Flask-Login | app.py authentication routes, User model, auth.html |
| SQLite, User and Expense records | SQLAlchemy User and Transaction models; Transaction handles both income and expenses |
| Add/edit/delete/view expenses | transaction_form, delete_transaction, dashboard routes |
| Categories and date filtering | Dashboard controls and shared filtered query |
| Date/amount sorting | Four ordering options |
| Monthly totals and category sums | Selected-month cards and category breakdown |
| Chart.js monthly and category charts | Line and doughnut charts in dashboard.js |
| Bootstrap responsive templates | base/auth/dashboard/transaction templates and style.css |
| Flash messages and form validation | Auth, transaction and budget flows; CSRF protection |
| Unit tests and error handling | tests/test_app.py, database and HTTP error handlers |
| Environment secrets and requirements | .env.example and requirements.txt |
| Production server and deployment prep | Gunicorn Procfile and persistent-disk Render blueprint |
| Income tracking requested by user | Transaction kind; income and net savings summaries |
| Budget use case | Monthly Budget model and comparison |
| Optional CSV export | Filtered, owner-scoped export |

## Demonstration checklist

1. Create two accounts and confirm that each sees only its own records.
2. Add Salary income of 10,000.00 and Food expense of 250.50 in the same month. Expected net savings: 9,749.50.
3. Edit the expense to 300.00. Expected net savings: 9,700.00.
4. Add another expense category and a transaction in another month; inspect both charts and monthly totals.
5. Filter by category/date/type and sort by amount. Export and inspect the CSV.
6. Set a budget below and above total expenses; observe over-budget and remaining values.
7. Cancel a deletion, then confirm it; inspect updated totals.
8. Resize the browser to mobile width and check forms and horizontally scrollable table.
9. Run the automated tests. Follow the README for hosting; deployment and live testing remain external steps.

## Submission contents

The archive includes source, templates, static assets, migration files, tests, requirements, environment example, deployment files, and documentation. It excludes local environments, dependency caches, real databases, secrets, and user data.

## Verification performed

On 7 December 2026, all five unittest integration tests passed. The initial Alembic migration was generated, reviewed, and successfully applied to a fresh local SQLite database. Tests render the application templates and exercise server routes. Browser visual inspection and public-host live testing have not been performed; the manual demonstration checklist above covers those remaining checks.
