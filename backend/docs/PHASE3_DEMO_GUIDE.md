# Phase 3 local demonstration and verification

This walkthrough uses only the explicitly named, loopback PostgreSQL database
`campussaver_demo_db`. It never writes synthetic CSV rows to PostgreSQL. All
demonstration accounts, restaurants, events, listings, bookings, quotes, and
orders are marked `[DEMO]`; two `[DEMO QA]` legacy listings intentionally show
expired and undated behavior. Do not connect this workflow to a shared or
production database.

## One-time setup

Use the project's `backend/.venv` on Windows. The initializer reads the local
`backend/.env` connection settings without displaying them, requires loopback
PostgreSQL, and derives a new URL for the isolated demo database. It generates
a separate signing secret and seven strong local passwords into ignored
`backend/.env.demo`; it refuses to overwrite that file.

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.init_demo_environment --allow-local-demo
.\.venv\Scripts\python.exe -m scripts.seed_demo_data --allow-local-demo
```

The seeder requires `--allow-local-demo`, creates only `campussaver_demo_db`
when absent, applies Alembic migrations there, and inserts missing rows by
stable demo names/email. It does not delete rows, reset sequences, change
existing account passwords, overwrite existing operational DBs, or recreate
synthetic rows. Running it again is idempotent. Account password values stay
in `.env.demo`; use local dotenv tooling to retrieve them interactively and do
not paste them into a terminal command, screenshot, or report.

| Account key | Email | Role | Seeded user ID |
| --- | --- | --- | ---: |
| `student_cold` | `demo.student.cold@campussaver.example` | student, cold start | 1 |
| `student_personalized` | `demo.student.personalized@campussaver.example` | student, completed meal history | 2 |
| `restaurant_north` | `demo.restaurant.north@campussaver.example` | restaurant partner | 3 (restaurant 1) |
| `restaurant_central` | `demo.restaurant.central@campussaver.example` | restaurant partner | 4 (restaurant 2) |
| `restaurant_east` | `demo.restaurant.east@campussaver.example` | restaurant partner | 5 (restaurant 3) |
| `organizer` | `demo.organizer@campussaver.example` | event organizer | 6 |
| `admin` | `demo.admin@campussaver.example` | administrator | 7 |

The seed currently includes 3 approved restaurants, 24 listings, 6 student
booking-history rows (3 completed by the personalized student, one cancelled,
two active example reservations), 2 events, 2 quotation requests/offers, and
1 confirmed event order. Listings use explicit initial-stock movements. The
Paneer Rice Bowl was listed at 20 units; its seeded completed and active
reservations leave 12 units. QA pricing listings cover 30, 90, 180, and 300
minutes to pickup. The cancelled booking has reserve and restoration movements.
The confirmed lunch quote/order and the separate open event with a current quote
show matching and analytics states. This is local scenario data, not customer
history or a claim of real capacity.

## Train synthetic-only demonstration artifacts

Generated datasets live under ignored `backend/datasets/synthetic/` and are
never copied into PostgreSQL. Their 90-day calendar is anchored to the current
Asia/Kolkata date so future API forecast requests can be demonstrated. A fixed
seed on a given local date reproduces the data and model run.

```powershell
.\.venv\Scripts\python.exe -m scripts.generate_synthetic_data --rows 1000 --seed 7
.\.venv\Scripts\python.exe -m scripts.train_demand_model --source synthetic
.\.venv\Scripts\python.exe -m scripts.train_surplus_model --source synthetic
.\.venv\Scripts\python.exe -m scripts.evaluate_models --source synthetic --seed 7
```

Training is an explicit command and writes only `ml_artifacts/{demand,surplus}/synthetic/`.
Actual artifact directories are not changed. Evaluation writes source-separated
reports under `evaluation_reports/synthetic/`; the authenticated API check
writes `evaluation_reports/demo/phase3-api-verification.json`. Reports and
artifacts are ignored by git. The API script checks all 16 routes, unauthenticated
denials, representative cross-role/tenant denials, source labels, forecast
values, and database row counts before/after read-only calls.

## Run the demo app

From `backend/`, start the API against `.env.demo`:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_demo_api --port 8001
```

From `frontend/`, use the demo API URL and a free Vite port:

```powershell
$env:VITE_API_URL = "http://127.0.0.1:8001"
npm run dev -- --host 127.0.0.1 --port 5174 --bypass-lock
```

Sign in separately with the emails above and their local `.env.demo` passwords.
Use student cold-start/personalized recommendations and filters; partner demand,
surplus, pricing and food-rescue panels; the organizer's open mixer matching
view; then admin analytics and model monitoring. The API handles and reports
model-data errors as unavailable states rather than substituting synthetic
forecasts for actual. Price suggestions remain advisory and do not change a
listing or booking snapshot. Synthetic artifacts and generated reports must be
visibly labeled demonstration-only.

Run the authenticated API workflow while the demo server is running:

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.verify_phase3 --allow-local-demo --base-url http://127.0.0.1:8001
```

## Measured synthetic run and limits

The checked-in generated output is not tracked. On 2026-12-05, the explicit
seed-7 synthetic training command selected Random Forest for demand by
validation MAE (final holdout: 83 scored observations, MAE 3.920, RMSE 5.209,
R² 0.0000037; historical-mean MAE 3.998, RMSE 5.397, R² -0.074). For surplus,
validation selected the simpler historical-mean baseline (112 scored
observations, MAE 4.528, RMSE 5.608, R² 0.637; Random Forest MAE 4.831, RMSE
6.097, R² 0.570). These are synthetic-only demonstration measurements, not
accuracy claims. See the generated report for horizon, coverage, dataset audit,
and per-restaurant figures. Actual-world model evaluation remains unavailable
until sufficient genuine historical data are provided through an explicitly
selected actual-data workflow.

Known limits include sparse genuine booking history and no observed exposure
for missing restaurant dates; listed initial supply is not verified food waste;
completed fixture bookings and quotes are not users' independent preferences,
confirmed pricing, or guaranteed event capacity. Student recommendation quality
and real-world matching accuracy are therefore unavailable. Never show the
fixture-generated analytics as live business evidence.

For a local unittest suite, run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q app scripts tests
.\.venv\Scripts\python.exe -m alembic current
```

When running Alembic in this demo context, `.env.demo` must be loaded first (the
API/seed commands do this); do not run migration commands against the default
application database to verify a local walkthrough. Keep browser screenshots
free of account passwords and tokens.
