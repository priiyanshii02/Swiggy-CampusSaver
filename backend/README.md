# CampusSaver backend

## Architecture

The backend uses FastAPI, SQLAlchemy 2, and PostgreSQL through Psycopg 3.
`app/core` contains configuration, roles, password hashing, token handling,
and authentication dependencies. `app/database/connection.py` owns the shared
SQLAlchemy engine, declarative base, and request-scoped session dependency.
`app/models` defines the persisted entities, `app/schemas` defines validated
request/response types, and `app/routers` contains the existing authentication and user endpoints.
Restaurant inventory uses the existing listing quantity as the available-stock
counter and records stock changes in an `inventory_movements` audit ledger.

The existing `/auth` and `/users` endpoints and `users` table are retained.
The existing `is_active` column represents account status. The application no
longer creates database tables during import or startup; Alembic migrations
manage schema changes. The first migration reuses an existing compatible
`users` table and creates missing domain tables while validating and tightening
the existing user constraints. It does not delete records. Use a reviewed,
backed-up migration for any future schema removal.

Restaurant listing endpoints derive the restaurant ID from the authenticated
partner's `RestaurantProfile`; the client cannot select or impersonate a
restaurant. A partner account must already have a restaurant profile.

## Configuration

Copy `.env.example` to `.env` in this directory and set values for your
environment. `.env` is ignored by Git.

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | Yes for database/API operations | PostgreSQL connection URL, e.g. `postgresql+psycopg://postgres:SET_PASSWORD_LOCALLY@localhost:5432/campussaver_db` |
| `SECRET_KEY` | Yes for JWT login/authentication | Long, randomly generated secret; never commit it |
| `APP_NAME` | No | API title and health response service name |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | JWT lifetime; defaults to `30` |
| `CORS_ORIGINS` | No | Comma-separated frontend origins; defaults to `http://localhost:5173` |

Database credentials and JWT keys are never included in health responses.
Without `DATABASE_URL`, the app can serve its liveness endpoint, while
database-dependent endpoints and database health return HTTP 503.

## Install and run

From `backend` in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env with your PostgreSQL URL and a private SECRET_KEY.
alembic upgrade head
uvicorn app.main:app --reload
```

Run `alembic upgrade head` before starting database-backed workflows. The
migration checks compatibility with the current `users` table and will stop
without changing existing records if required columns are missing or an
existing role is outside the supported role set.

## Migrations

Run these commands from `backend` with the environment configured:

```powershell
alembic upgrade head
alembic current
alembic history
```

Some migrations are intentionally non-reversible because downgrading could
delete order or inventory history. Back up the database and create an explicit,
reviewed follow-up migration for any rollback or removal.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The tests cover model metadata, listing management, discovery filters, order
lifecycle, inventory adjustments, booking reservations/cancellations, role
authorization, organizer event creation/editing/cancellation, visibility rules,
sorting, and pagination. Database
connectivity and migrations should also be checked against a PostgreSQL
instance configured through `DATABASE_URL`.

## API

Existing authentication and user routes remain unchanged. Restaurant listing
management is available to authenticated restaurant partners:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Welcome response |
| `GET` | `/health` | Backward-compatible database health check used by the frontend |
| `GET` | `/api/health` | Liveness check |
| `GET` | `/api/db-health` | Database connectivity check |
| `POST` | `/api/restaurant/listings` | Create a draft listing |
| `GET` | `/api/restaurant/listings?listing_status=all` | List this partner's listings; filter with `published`, `draft`, or `paused` |
| `GET` | `/api/restaurant/listings/{listing_id}` | Get one of this partner's listings |
| `PUT` | `/api/restaurant/listings/{listing_id}` | Update a listing |
| `PATCH` | `/api/restaurant/listings/{listing_id}/publish` | Publish a valid draft |
| `PATCH` | `/api/restaurant/listings/{listing_id}/pause` | Pause a published listing |
| `PATCH` | `/api/restaurant/listings/{listing_id}/resume` | Resume a paused listing |
| `DELETE` | `/api/restaurant/listings/{listing_id}` | Soft-remove a listing |
| `GET` | `/api/student/listings` | Browse published listings with search, filters, sorting, and pagination (student role) |
| `GET` | `/api/student/listings/{listing_id}` | Read one discoverable listing (student role) |
| `GET` | `/api/student/categories` | List categories with currently available food (student role) |
| `POST` | `/api/student/bookings` | Reserve published food and create a pending booking (student role) |
| `GET` | `/api/student/bookings` | List the authenticated student's bookings (student role) |
| `GET` | `/api/student/bookings/{booking_id}` | Read one of the authenticated student's bookings |
| `POST` | `/api/student/bookings/{booking_id}/cancel` | Cancel a pending or confirmed booking and restore stock |
| `GET` | `/api/student/orders` | List the authenticated student's orders; optionally filter with `status` |
| `GET` | `/api/student/orders/{order_id}` | Get one of the authenticated student's orders |
| `PATCH` | `/api/student/orders/{order_id}/cancel` | Cancel an eligible order and restore stock |
| `GET` | `/api/restaurant/orders` | List orders belonging to the authenticated partner's restaurant |
| `GET` | `/api/restaurant/orders/{order_id}` | Get one order belonging to the partner's restaurant |
| `PATCH` | `/api/restaurant/orders/{order_id}/status` | Advance an order through its permitted lifecycle |
| `GET` | `/api/restaurant/inventory` | List this partner's listing stock and reservation totals |
| `GET` | `/api/restaurant/inventory/{listing_id}` | Get inventory for one owned listing |
| `PATCH` | `/api/restaurant/inventory/{listing_id}` | Set available quantity; include a reason |
| `GET` | `/api/restaurant/inventory/{listing_id}/history` | Read paginated stock movement history |
| `POST` | `/api/events` | Create an event as an authenticated event organizer |
| `GET` | `/api/events?q=&status=` | List/search the organizer's events; admins can view all |
| `GET` | `/api/events/{event_id}` | Get an owned event; admins can view any event |
| `PUT` | `/api/events/{event_id}` | Update an owned draft/open event |
| `PATCH` | `/api/events/{event_id}/status` | Advance event status through allowed transitions |
| `DELETE` | `/api/events/{event_id}` | Soft-cancel an eligible event |
| `POST` | `/api/reports` | Create an issue report for any authenticated user |
| `GET` | `/api/admin/dashboard` | Return live platform statistics (admin role) |
| `GET` | `/api/admin/users` | Search, filter and paginate users (admin role) |
| `GET` | `/api/admin/users/{user_id}` | Read user and restaurant-profile details (admin role) |
| `PATCH` | `/api/admin/users/{user_id}/status` | Activate or deactivate an eligible account (admin role) |
| `GET` | `/api/admin/listings` | Search, filter and paginate listings (admin role) |
| `GET` | `/api/admin/listings/{listing_id}` | Read a listing for moderation (admin role) |
| `PATCH` | `/api/admin/listings/{listing_id}/status` | Pause or remove a listing and create an audit record |
| `GET` | `/api/admin/bookings` | Search, filter and paginate bookings (admin role) |
| `GET` | `/api/admin/bookings/{booking_id}` | Read booking and related-party details (admin role) |
| `GET` | `/api/admin/events` | Search, filter and paginate campus events (admin role) |
| `GET` | `/api/admin/events/{event_id}` | Read organizer and event details (admin role) |
| `GET` | `/api/admin/reports` | Search and paginate issue reports (admin role) |
| `GET` | `/api/admin/reports/{report_id}` | Read report details and resolution notes (admin role) |
| `PATCH` | `/api/admin/reports/{report_id}/status` | Resolve or reject a report and create an audit record |
| `GET` | `/api/admin/audit-logs` | Read paginated administrative audit history |
| `GET` | `/api/restaurant/directory` | List approved restaurants for an event organizer's request form |
| `POST` | `/api/events/{event_id}/quotation-requests` | Send a tailored food request to one or more approved restaurants |
| `GET` | `/api/events/{event_id}/quotations` | Compare quotations for an event (owner only) |
| `GET` | `/api/restaurant/quotation-requests` | View quotation requests sent to this restaurant |
| `POST` | `/api/quotation-requests/{request_id}/quotations` | Submit one itemized quotation for a restaurant request |
| `GET` | `/api/restaurant/quotations` | List this restaurant's quotation submissions |
| `GET` | `/api/quotations/{quotation_id}` | Read a quotation as its event organizer or restaurant partner |
| `PATCH` | `/api/quotations/{quotation_id}/status` | Review/reject as event owner, or withdraw as submitting restaurant |
| `POST` | `/api/quotations/{quotation_id}/accept` | Accept an eligible quotation and create its event order (event owner only) |
| `GET` | `/api/events/{event_id}/order` | Track the accepted order as the event owner |
| `GET` | `/api/restaurant/event-orders` | List event orders assigned to this restaurant |
| `GET` | `/api/event-orders/{order_id}` | Read an event order as its organizer or assigned restaurant |
| `PATCH` | `/api/event-orders/{order_id}/status` | Advance restaurant order status or cancel while still confirmed |
| `POST` | `/auth/register` | Register a student |
| `POST` | `/auth/login` | Authenticate and receive a bearer token |
| `GET` | `/users/me` | Current authenticated user's profile |
| `GET` | `/users/admin-check` | Admin authorization check |
| `GET` | `/users/student-dashboard` | Student authorization check |
| `GET` | `/users/restaurant-dashboard` | Restaurant-partner authorization check |
| `GET` | `/users/event-dashboard` | Event-organizer authorization check |

FastAPI's OpenAPI documentation is available at `/docs`. Listing categories
accepted for new listings are `meals`, `snacks`, `bakery`, `beverages`,
`desserts`, `produce`, and `other`. Image upload storage is not configured;
listings may optionally include an HTTP(S) image URL.

Student discovery only returns `published` listings and legacy `available`
listings; drafts, paused, removed, expired, and legacy sold-out listings are
not browseable. The listing endpoint accepts `q`, `category`, `min_price`,
`max_price`, `location`, `restaurant`, `pickup_time`, `available_only`,
`sort_by`, `page`, and `page_size` query parameters. Price filters use the
discounted price. `available_only` defaults to `true`; setting it to `false`
can reveal a published listing with zero quantity, which is explicitly
returned with `availability_status: "sold_out"`. Sort values are `price_asc`,
`price_desc`, `newest`, and `discount_desc`. Results include `items`, `total`,
`page`, `page_size`, and `pages`.

Booking requests accept `listing_id`, `quantity`, and optional
`pickup_information`; prices are calculated on the server. Stock is reserved
with a conditional SQL update in the same transaction as the booking insert,
so simultaneous requests cannot oversell. Cancellation is allowed for
`pending` and `confirmed` bookings only; the booking state change and stock
restoration commit together, and subsequent cancellation attempts do not
restore stock again. `unit_price` records the discounted price at booking
time. It is nullable only for legacy bookings created before the price
snapshot migration. This module does not charge or process payments.

Orders reuse the `bookings` table. Restaurant status transitions are
`pending` → `confirmed` → `ready_for_pickup` → `completed`; students may cancel
only `pending` or `confirmed` orders through the existing atomic cancellation
flow. Restaurant order responses include only the student's name, not email or
phone. Legacy `no_show` records remain readable but cannot transition.

Inventory reservations use a conditional stock update and write the booking
and movement record in the same transaction. Eligible cancellations restore
stock and add one cancellation movement atomically; duplicate cancellation
cannot restore stock again. Completed orders remain consumed. The inventory
dashboard reports available quantity, active reservations, and total listed
quantity (available plus non-cancelled bookings). New listings and existing
listings at migration time receive an opening-stock movement. Manual stock
updates set the available quantity and require a reason; when an active listing
reaches zero it is marked sold out and cannot be booked.

Event organizers can create events with a future-or-today date, start/end time,
venue, campus location, attendee count, food requirements, dietary preferences,
special instructions, and budget. Event status transitions are `draft` →
`open` → `confirmed` → `completed`; eligible draft, open, and confirmed events
may be cancelled. `DELETE /api/events/{event_id}` marks an event cancelled
rather than deleting its record. Organizers only see and manage their own
events; admins can view and manage all events, but event creation is restricted
to organizers. Search and status filters are supported on the event list.
Migration `20261204_0006` adds event times, campus and preference fields, and
update timestamps; legacy `planning` statuses become `draft`, and existing
events receive safe defaults for fields that were not previously stored.

Bulk event quotations use the existing `restaurant_quotations` table, extended
with request, pricing, fulfillment, and validity details. Each restaurant
invitation is a separate `quotation_requests` row, scoped to that recipient.
The organizer must own an open event and can send requests only to approved
restaurants. Restaurant partners can read and answer only requests addressed
to their own profile. Quotation totals are checked against unit price,
quantity, and additional charges. The event owner may mark offers under
review, reject them, or accept one offer; a transaction locks the event and
creates exactly one `event_orders` record, rejecting competing offers. Event
orders are unique per event, so this workflow does not support split catering
orders. The accepted total is checked against the selected request's budget.
Restaurant partners advance order status from confirmed to preparing, ready,
and completed; the event owner may cancel an order only while confirmed.

Migration `20261204_0007` creates request/order tables and extends existing
quotation rows without deleting historical records. Accepted legacy
quotations are backfilled as confirmed event orders; the migration stops if
an event has conflicting accepted quotations, requiring those records to be
resolved first.

Admin APIs require an authenticated user with the `admin` role. Dashboard
statistics are calculated from database records. Admin user, listing,
booking, event, report, and audit list endpoints use SQLAlchemy filtering and
consistent `page`, `page_size`, and `pagination` response fields. Account
activation/deactivation is audited; administrators cannot deactivate their own
account or other admin accounts. Listing and report moderation are also audited.

Issue reports support `pending`, `under_review`, `resolved`, and `rejected`
statuses. Migration `20261204_0008` adds event references, resolution notes,
timestamps, and the `admin_audit_logs` table. Legacy `open`, `reviewing`, and
`dismissed` report statuses are mapped to `pending`, `under_review`, and
`rejected` without deleting records.

The React app uses `VITE_API_URL` and defaults to `http://localhost:8000`.
Set it in `frontend/.env` when the backend runs at a different origin.

## Phase 3, Module 1: ML environment and data preparation

The ML preparation package uses the existing `SessionLocal` SQLAlchemy
configuration and reads the current `FoodListing`, `Booking`,
`InventoryMovement`, `RestaurantProfile`, and `CampusEvent` models. It does not
create a second connection or change the database schema. Install the pinned
Python 3.13-compatible NumPy, Pandas, Scikit-learn, and Joblib dependencies
with `python -m pip install -r requirements.txt`.

From this directory, with `.env` configured and migrations applied, inspect
the data available for initial development:

```powershell
python -m scripts.check_dataset
```

An empty or unconfigured database is reported cleanly. The readiness flag is a
minimum-volume heuristic (at least 30 prepared demand rows across 14 days and
30 initial-stock rows), not a claim that the data is representative or ready
for production.

Generate optional reproducible examples without writing to PostgreSQL:

```powershell
python -m scripts.generate_synthetic_data
python -m scripts.generate_synthetic_data --rows 1000 --seed 7
```

The generator writes clearly marked CSVs under `datasets/synthetic/` by
default. Change its destination with `--output-dir`. Actual database extracts
are not automatically written to disk. Generated datasets and model artifacts
are ignored by Git; `.gitkeep` files preserve the empty directories.

`app.ml.data_loader.extract_ml_data()` returns curated source frames. User IDs,
contact details, credentials, pickup instructions, and unrelated free text are
not included. The demand dataset has one row per listing and Asia/Kolkata
booking date; `daily_booked_quantity` counts all recorded booking quantities,
including bookings later cancelled or marked no-show. Status is not a feature,
since it is a post-booking outcome. This is observed reservation intent, not
unconstrained demand: stockouts can prevent demand from being recorded, and
dates with no booking are omitted rather than assumed to be zero-demand days.

The surplus dataset aggregates each historical `initial_stock` movement's
`new_quantity` by restaurant and local date. Current `available_quantity` and
later movement outcomes are excluded. Mutable listing fields are not model
inputs. Booking hour is retained as descriptive timing context in the daily
demand frame, not an input, because observed booking times occur during the
target day. Calendar values are derived in Asia/Kolkata while timestamps remain
timezone-aware. The module does not persist real extracts or train models
automatically.

Run the focused ML preparation tests alongside the existing test suite:

```powershell
python -m unittest discover -s tests -p "test_ml_*.py" -v
python -m unittest discover -s tests -p "test_demand_api.py" -v
python -m unittest discover -s tests -v
```

## Phase 3, Module 2: Demand forecasting

Training is an explicit command and never runs during FastAPI startup. From
`backend`, choose one source:

```powershell
python -m scripts.train_demand_model --source actual
python -m scripts.train_demand_model --source synthetic
```

`actual` uses the live PostgreSQL data through the existing SQLAlchemy session
and stops with an insufficient-history message when there are not enough
observations. It never substitutes generated data. `synthetic` uses only the
clearly labelled CSV under `datasets/synthetic/`, generating a fixed-seed
example file when needed. Synthetic artifacts are demonstration-only and are
stored separately from actual artifacts under `ml_artifacts/demand/{source}/`.
All generated datasets and trained artifacts are ignored by Git.

The training target is daily restaurant-level sum of recorded booking
quantities. Bookings count toward the target even if subsequently cancelled or
marked no-show. Those outcomes are not features. This target measures observed
bookings, not unconstrained customer demand: stockouts can suppress recorded
bookings. A date with no booking is omitted because this schema cannot prove
that restaurant listings were active and exposed on that date.

Calendar features use Asia/Kolkata. Lag 1, lag 7, and the rolling mean use the
seven most recent prior observed restaurant-days; absent calendar dates are
never filled with zero. Evaluation and forecasting are walk-forward: held-out
actual targets are never fed into later held-out lag features. Future recursive
steps use prior predictions. The historical weekday mean baseline is compared
with a seeded Random Forest. The saved model is selected by held-out MAE, with
the baseline winning ties. MAE and RMSE are reported; R² is `null` when the
held-out values make it undefined. Evaluation scores only held-out days with
recorded bookings, which limits interpretation. Synthetic metrics are not
evidence of real-world accuracy.

Artifacts include model type, source, training time, date ranges, sample
counts, feature names, model version, and comparison metrics. Loaders use only
fixed, source-specific artifact paths; API callers cannot provide model paths.

### Forecast API

Both endpoints require a bearer token. Restaurant partners can query only the
restaurant profile they own; admins can query an existing restaurant. Students
and event organizers receive 403. `source` defaults to `actual`; requesting
`source=synthetic` explicitly opts into a demonstration forecast.

```text
GET /ai/demand/forecast?restaurant_id=12&start_date=YYYY-MM-DD&horizon=7&source=actual
GET /ai/demand/model-info?restaurant_id=12&source=actual
```

PowerShell request example (replace the token with a locally obtained bearer
token):

```powershell
$headers = @{ Authorization = "Bearer <access-token>" }
Invoke-RestMethod -Headers $headers -Uri "http://localhost:8000/ai/demand/forecast?restaurant_id=12&start_date=YYYY-MM-DD&horizon=7&source=actual"
```

The horizon is 1–30 days and the start date must be today or later in the
campus timezone. For example, the forecast response has this shape (values are
illustrative placeholders, not measured performance):

```json
{
  "restaurant_id": 12,
  "start_date": "YYYY-MM-DD",
  "horizon": 7,
  "dataset_source": "actual",
  "demonstration_only": false,
  "advisory_note": "Advisory estimate of observed booking quantities; not unconstrained customer demand.",
  "model": { "model_version": "demand-forecast-v1", "model_type": "historical_mean", "dataset_source": "actual" },
  "forecasts": [{ "date": "YYYY-MM-DD", "predicted_booked_quantity": 0.0 }]
}
```

Model info returns train/test date ranges and sample counts, input feature
names, selected model, and MAE/RMSE/R² comparison for both models. Missing
artifacts return 503; insufficient restaurant history returns 409; an unknown
restaurant returns 404; invalid dates and horizons return 422. Forecasts are
advisory and do not reserve stock or modify bookings.

The model-info response has this shape; metric placeholders are computed from
the selected artifact at training time:

```json
{
  "model_version": "demand-forecast-v1",
  "model_type": "historical_mean",
  "dataset_source": "actual",
  "demonstration_only": false,
  "comparison_metrics": {
    "historical_mean": { "mae": "<computed>", "rmse": "<computed>", "r2": "<computed or null>" },
    "random_forest": { "mae": "<computed>", "rmse": "<computed>", "r2": "<computed or null>" }
  }
}
```

## Phase 3, Module 3: Surplus quantity prediction

Train separately from either source (from `backend`):

```powershell
python -m scripts.train_surplus_model --source actual
python -m scripts.train_surplus_model --source synthetic
```

Actual training reads `initial_stock` movements and uses their `new_quantity`,
joined to the listing's restaurant, converted to Asia/Kolkata local dates, then
summed per restaurant/day. Movement IDs are deduplicated. Booking reservations,
cancellations, manual adjustments, current `available_quantity`, and mutable
listing fields are excluded. Missing calendar days stay unknown. The target is
listed initial supply only; it is neither total restaurant food waste nor
unlisted surplus. Empty or sparse actual history exits as `insufficient_data`;
no synthetic values are inserted into PostgreSQL.

The seeded Random Forest is compared with a restaurant weekday historical mean
on a chronological holdout using recursive multi-day forecasts. Predictions,
never held-out future actuals, feed later lag features. Lag and rolling features
require all seven immediately preceding calendar dates to be known. The model
with lower held-out MAE is selected (baseline wins ties); MAE, RMSE, and R²
(when defined) are reported. Synthetic scores demonstrate pipeline behavior,
not real accuracy. Artifacts are kept separately at
`ml_artifacts/surplus/{actual,synthetic}/`, isolated from demand artifacts.

Both endpoints require a bearer token. Partners can access their own restaurant
only; admins can access any existing restaurant; students and event organizers
are forbidden. Source defaults to actual, and synthetic must be requested
explicitly:

```text
GET /ai/surplus/forecast?restaurant_id=12&start_date=YYYY-MM-DD&horizon=7&source=actual
GET /ai/surplus/model-info?restaurant_id=12&source=actual
```

The forecast response includes `dataset_source`, `demonstration_only`, model
metadata, an advisory note, and daily `predicted_surplus_quantity` values. The
horizon is 1–30 days; the start date must be today or later in Asia/Kolkata.
Missing models return 503, insufficient history returns 409, unknown restaurants
return 404, and invalid parameters return 422. Predictions are nonnegative,
advisory only, and never modify inventory or create food listings.

Example response shape (values are illustrative):

```json
{
  "restaurant_id": 12,
  "start_date": "YYYY-MM-DD",
  "horizon": 2,
  "dataset_source": "synthetic",
  "demonstration_only": true,
  "advisory_note": "Estimate of listed initial-stock supply only; not total food waste or unlisted surplus. Does not change inventory or create listings.",
  "model": { "model_version": "surplus-forecast-v1", "model_type": "random_forest" },
  "forecasts": [
    { "date": "YYYY-MM-DD", "predicted_surplus_quantity": 24.5 },
    { "date": "YYYY-MM-DD", "predicted_surplus_quantity": 25.1 }
  ]
}
```

If training reports insufficient data, inspect initial-stock movement coverage
and allow at least seven consecutive daily observations plus enough dates for
a chronological evaluation. Synthetic data is generated by
`python -m scripts.generate_synthetic_data` and marked as demonstration data.

## Phase 3, Module 4: Dynamic pricing recommendations

The rule engine is advisory and read-only. Given an established number of
minutes until pickup closes, it discounts the current discounted price by the
time rule plus the inventory rule, capped at a combined 30%: over 240 minutes
adds 0%; 120–240 adds 5%; 60–under 120 adds 10%; 30–under 60 adds 15%; and
under 30 adds 20%. Inventory below 10 adds 0%; 10–19 adds 5%; and 20 or more
adds 10%. The resulting price is rounded to two decimal places, never exceeds
the current or regular price, and is bounded below by 30% of regular price.
If the current discounted price is already below that floor, it is preserved
without an increase. A zero regular price is valid. A sold-out or closed pickup
window has no active recommendation.

These thresholds and the floor are configurable heuristic defaults, not
validated optimal business policies. Existing food-safety/listing eligibility
checks are still applied. No listing, inventory, booking, or booking price is
changed.

### Pickup date and legacy records

`food_listings.pickup_date` is a nullable `DATE` in the Asia/Kolkata campus
calendar. The pickup window is interpreted on that date, with the existing
same-day rule that start time must precede end time; overnight windows are not
supported. Date/time inputs with offsets are rejected. New drafts may omit the
date, but publishing or resuming requires a valid date today or later and an
end time that has not passed. Same-day expired listings are hidden from student
discovery and cannot be booked. Legacy rows stay null and are never assigned an
inferred date. An update that omits `pickup_date` preserves the stored value;
partners explicitly set a valid date to publish a legacy draft or restore an
eligible listing. Legacy active listings remain discoverable/bookable until
their date is explicitly set, since their expiration cannot be established.

Apply the migration from `backend` after configuring `DATABASE_URL`:

```powershell
python -m alembic upgrade head
```

Revision `20261205_0009` only adds a nullable column and index. It preserves all
rows and leaves every legacy `pickup_date` null.

The partner endpoint requires authentication and returns only the caller's
listing; admins may inspect any existing listing. Students and event
organizers are forbidden. Unknown and non-owned listings return 404.

```text
GET /ai/pricing/recommendation/{listing_id}
```

Example successful response (illustrative values):

```json
{
  "listing_id": 12,
  "restaurant_id": 4,
  "available": true,
  "unavailable_reason": null,
  "pickup_date": "2026-12-05",
  "regular_price": "100.00",
  "current_discounted_price": "80.00",
  "recommended_discounted_price": "68.00",
  "current_discount_percentage": 20.0,
  "recommended_discount_percentage": 32.0,
  "additional_savings": "12.00",
  "available_quantity": 12,
  "minutes_until_pickup_closes": 90.0,
  "time_based_adjustment_percent": 10.0,
  "inventory_based_adjustment_percent": 5.0,
  "forecast_based_adjustment_percent": 0.0,
  "pricing_strategy": "rule_based",
  "applied_constraints": ["price_not_above_regular_price", "price_not_above_current_discounted_price", "nonnegative_price"],
  "forecast_availability": { "available": false, "source": null, "reason": "Forecast adjustments are disabled pending actual-data validation." },
  "reasons": ["Pickup closes in 90 minutes; time rule adds 10%.", "Available quantity is 12; inventory rule adds 5%."],
  "recommendation_timestamp": "2026-12-05T16:00:00+05:30",
  "advisory_only": true
}
```

Legacy listing response: when `pickup_date` is null, the endpoint returns
`available: false`, keeps the current price as the recommendation, and explains
that the date is missing. No date is inferred from `created_at`.

Forecast context is disabled by default until actual data has been validated.
If explicitly enabled in the pricing policy, only actual, non-demonstration
demand and surplus forecasts can pass the gate: metadata must be at most 30
days old, include at least 60 scored holdout samples with R² of at least 0.20,
match the restaurant and pickup date, and include both comparable daily
quantities. Context can only add a bounded discount when forecasted restaurant
supply exceeds demand by more than 25%; high demand never raises a price.
Restaurant-day forecasts are treated only as small restaurant-level context,
not listing-specific or remaining-hour demand. Missing, stale, weak, or
incompatible forecasts fall back to rules with a recorded reason. Since actual
models are not currently validated, no forecast adjustments are applied in
normal API operation. Synthetic forecasts are
excluded from operational recommendations.

Manual verification: authenticate as a restaurant partner and request the
recommendation for one of that partner's listings, then try a different
restaurant's listing and confirm it is not exposed. Request an unknown ID and
verify the 404 response. Create a draft with a future `pickup_date`, publish it,
and request its recommendation near pickup close. Check that the calculated
deadline uses Asia/Kolkata and that listing prices, inventory movement history,
and existing booking price snapshots remain unchanged. A legacy listing with a
null date should return an unavailable recommendation.

### Frontend follow-up for Module 10

No frontend files were changed. The current restaurant listing form does not
collect or submit `pickup_date`, so new drafts need a Module 10 update to add a
date input and include it in create/edit payloads before partners can publish
them. Display the date alongside pickup times in listing cards, details,
booking confirmations, and order views. Existing screens remain compatible
with API responses where `pickup_date` is null.

Troubleshooting: run `python -m scripts.check_dataset` to inspect actual source
counts. If actual training reports insufficient history, collect more real
bookings and rerun the actual command; do not treat synthetic output as an
actual model. If an API reports no model, explicitly train the selected source
first. For demo requests, also keep the generated synthetic CSV in
`datasets/synthetic/`.

## Phase 3, Module 5: Student food recommendations

`GET /ai/recommendations/student` is available only to an authenticated student.
The service derives its profile from that student's own `completed` bookings;
cancelled, pending, and no-show rows are not positive signals. Historical price
preference uses the median of saved booking `unit_price` snapshots, never the
listing's current price. Category, food name, and description signals come
from the current listing record because historical metadata snapshots do not
exist; recommendations explain this only through generic preference reasons
and do not expose another user's history. No sensitive or dietary traits are
inferred.

The content signal applies scikit-learn TF-IDF to the concatenated food name,
description, category, and restaurant name from usable completed bookings and
uses cosine similarity against each candidate. If vocabulary is empty or text
is insufficient, the deterministic fallback is that candidate's category
frequency divided by the most frequent booked category count. New students,
students with fewer than two usable completed booking records, and students
with no usable historical content receive `cold_start` ranking; sparse history
is not used as though it were a stable profile. TF-IDF needs no trained model
artifact.

Each score component is normalized to `[0, 1]`:

- Food preference: TF-IDF cosine similarity; fallback category frequency / highest category frequency. An explicit category filter supplies a match value of 1 for the filtered candidates.
- Budget: with an explicit `max_price`, `max(0, 1 - discounted_price / max_price)` (with zero budget/zero price scoring 1). Otherwise, when history has saved prices, `max(0, 1 - abs(discounted_price - median_booking_unit_price) / max(median_booking_unit_price, 1))`.
- Campus: 1 for an exact campus name match and 0.75 for a partial campus name match when a campus filter is selected.
- Discount: `(regular_price - discounted_price) / regular_price`; zero when regular price is zero.
- Pickup urgency: `max(0, 1 - minutes_until_close / 1440)`, capped at 1.

The defaults are food preference 30%, budget 25%, campus 20%, discount 15%,
and urgency 10%. The ranking score is `100 * sum(component * weight) / sum(available component weights)`; components without evidence are omitted and the remaining weights are renormalized. Explicit filters are hard candidate filters before ranking. A maximum budget is always a hard ceiling. Equal scores break ties by larger actual discount, earlier pickup date/deadline, then listing ID. Scores are ranking values, not probabilities or confidence.

Only approved-restaurant listings with published/available status, positive
stock, a non-empty food-safety information field, a non-null pickup date, and
an unexpired Asia/Kolkata pickup deadline are candidates. The presence of
food-safety information is an existing listing eligibility field, not a food
safety guarantee. Location matching uses campus names only; the service does
not claim distance. Recommendations never use dynamic-pricing suggestions,
synthetic forecasts, or any model artifacts, and never create bookings or
change stock or prices.

### Endpoint

```text
GET /ai/recommendations/student?campus_location=North&category=meals&min_price=20&max_price=150&pickup_date=YYYY-MM-DD&restaurant_id=4&limit=10&offset=0
```

Every query parameter is optional. `category` must be one of the supported
listing categories; prices must be nonnegative and `min_price` cannot exceed
`max_price`; pickup dates cannot be in the past. `limit` is 1–50 and `offset`
is 0–10000. The service scores at most the 500 earliest-closing eligible
candidates after filters, then sorts and paginates that bounded pool. The
response distinguishes `total_eligible` from `total_ranked` and reports the
candidate limit so callers can see this bound.

Example response shape:

```json
{
  "strategy": "personalized",
  "total_eligible": 1,
  "total_ranked": 1,
  "limit": 10,
  "offset": 0,
  "returned": 1,
  "candidate_limit": 500,
  "candidate_count": 1,
  "sufficient_booking_history": true,
  "ranking_method": "tfidf_cosine",
  "recommendation_timestamp": "2026-12-05T16:00:00+05:30",
  "recommendations": [{
    "listing_id": 12,
    "food_name": "Vegetable biryani",
    "description": "Spiced rice bowl",
    "category": "meals",
    "image_url": null,
    "restaurant_id": 4,
    "restaurant_name": "Campus Cafe",
    "campus_location": "North Campus",
    "regular_price": "100.00",
    "discounted_price": "70.00",
    "discount_percentage": 30.0,
    "available_quantity": 5,
    "pickup_date": "2026-12-07",
    "pickup_start_time": "12:00:00",
    "pickup_end_time": "14:00:00",
    "recommendation_score": 72.5,
    "component_scores": {"food_preference": 0.8, "discount_attractiveness": 0.3, "pickup_urgency": 0.9},
    "recommendation_reasons": ["Matches a category from your completed booking history.", "Offers a 30% discount from its regular price."]
  }]
}
```

Manual verification: log in as a student with no completed bookings and request
recommendations; verify `cold_start`, then try category, campus, and maximum
price filters. Complete at least two bookings in a test environment and verify
`personalized` strategy and history-based reasons. Confirm a different
student's bookings do not affect the response, and that sold-out, pending
restaurant, undated, and expired listings are absent. Check that listing
quantities, prices, bookings, and inventory movement counts do not change.

Limitations: content signals use mutable current listing text/category rather
than historical snapshots; candidate processing is capped at 500 per filtered
request; and sparse actual booking data can limit personalization quality.
Collaborative filtering could be evaluated later when sufficient privacy-safe
interaction volume exists, but this module does not implement it.

## Phase 3 Module 6: Event Restaurant Matching

`GET /ai/events/{event_id}/restaurant-matches` ranks approved restaurants for an
open, future campus event owned by the authenticated event organizer. It is a
read-only advisory endpoint. Draft/closed/past events and events with an
accepted event order are rejected; another organizer's event returns 404.
Restaurant partners, students, and administrators do not have access.

The bounded candidate pool includes up to 300 approved restaurants, ordered by
name and ID. Optional `campus_location` and `restaurant_id` parameters filter
the pool. `limit` is 1–50 and `offset` is 0–10000. Response counts distinguish
eligible restaurants from the bounded ranked pool.

Component weights are food text 30%, current-event budget 25%, capacity
evidence 20%, normalized campus name 15%, and completed prior event order
volume 10%. Food text uses TF-IDF cosine similarity with keyword Jaccard
fallback; menu/listing text indicates textual overlap only. Budget scores use
only an active, scope-checked quote for this event. The quote total must agree
with unit price, quantity, and charges, and its request must match the event,
organizer, restaurant, date, and attendee count. Per-item budget comparison is
available only when the offer covers all requested item quantities. Numeric
prices use the application's shared currency convention because no currency
code is stored.

Capacity uses an explicit compatible current-event offer or a per-person offer
from a completed past event order. Historical quantities show past evidence,
not future availability. Current food listing stock is not used as catering
capacity. Location matches only normalized exact campus names. Past performance
is completed event order volume, available after three records and normalized
as `min(completed_orders / 5, 1)`; it is not a success rate or reliability
rating. Cancelled orders are excluded because records do not show who was
responsible. Text similarity does not verify dietary capability, food safety,
delivery coverage, or availability.

Available weighted components are renormalized to produce the 0–100 matching
score. Evidence coverage is the available weight divided by all configured
weight. Sorting uses `matching score × evidence coverage`, then matching
score, restaurant name, and ID. This adjustment is a ranking heuristic, not a
probability. Missing budget/capacity evidence remains unknown; it does not
invent a price or capacity. Only quotations associated with the requested
event are returned. Historical data contributes counts and per-person quantity
evidence, never historical prices. Synthetic forecasts are not used. The
endpoint never changes prices, listings, bookings, or event orders.

Example request:

```text
GET /ai/events/42/restaurant-matches?campus_location=North&limit=10&offset=0
```

Example response shape (illustrative):

```json
{
  "event_id": 42,
  "event_name": "Vegetarian lunch",
  "event_date": "2026-12-08",
  "event_status": "open",
  "event_budget": "1000.00",
  "expected_attendees": 20,
  "budget_per_attendee": "50.00",
  "campus_location": "North Campus",
  "total_eligible_candidates": 1,
  "total_ranked_candidates": 1,
  "limit": 10,
  "offset": 0,
  "returned": 1,
  "candidate_limit": 300,
  "candidate_count": 1,
  "matching_timestamp": "2026-12-05T16:00:00+05:30",
  "advisory_information": "Matches are evidence-based ranking suggestions, not confirmed catering availability, dietary compliance, food safety, or guaranteed delivery.",
  "matching_policy": "Sort by matching score × evidence coverage, then matching score, then restaurant name and ID. The evidence adjustment is a ranking heuristic, not a probability.",
  "matches": [{
    "restaurant_id": 9,
    "restaurant_name": "Campus Cafe",
    "description": "Vegetarian rice meals",
    "campus_location": "North Campus",
    "matching_score": 54.0,
    "evidence_coverage": 0.45,
    "evidence_adjusted_rank": 24.3,
    "component_scores": {"food_compatibility": 0.31, "campus_location_compatibility": 1.0},
    "ranking_strategy": "evidence_weighted",
    "food_similarity_method": "tfidf_cosine",
    "food_safety_or_dietary_capability_verified": false,
    "budget_compatibility_status": "unknown",
    "selected_budget_quote_id": null,
    "current_event_quotations": [],
    "capacity_evidence_status": "unknown",
    "capacity_evidence_quantity": null,
    "capacity_evidence_unit": null,
    "capacity_evidence_note": "Current bulk-order capacity requires confirmation.",
    "historical_performance": {"completed_order_count": 0, "minimum_sample_count": 3, "score": null, "interpretation": "Past completed-order volume only; no cancellation responsibility or reliability rate is recorded."},
    "matching_reasons": ["Normalized campus locations match; delivery coverage is not guaranteed."],
    "missing_evidence": ["No valid, scope-compatible current-event price is available; affordability is unknown.", "Current bulk-order capacity requires confirmation."],
    "advisory_only": true
  }]
}
```

Manual verification: request matches as an organizer for an owned open future
event, then try another organizer's event and a student account. Confirm that
an approved restaurant without historical data remains eligible, missing price
and capacity remain unknown, and only a matching active quote for this event
appears. Compare listing, quotation, booking, and event-order records before
and after; the endpoint should not modify them.

Limitations: candidate ranking examines at most 300 restaurants per request;
menu similarity is not dietary or food-safety verification; historical order
counts lack outcome attribution; and the application stores no currency code.
Module 10 frontend work should add an organizer event-match view showing the
score, evidence coverage, reasons, unknown evidence, advisory limitations, and
links to existing quote workflows. No frontend changes are included here.

## Phase 3 Module 7: Food Waste Analytics

The read-only analytics service uses the operational SQLAlchemy database only:
`food_listings`, `inventory_movements`, `bookings`, and
`restaurant_profiles`. It does not load CSV fixtures or trained model
artifacts. Aggregation keeps inventory movements and booking status totals in
separate queries to avoid join multiplication; no student identifiers or
booking histories are returned. Results are generated at request time and do
not mutate listings, bookings, or inventory.

### Date ranges and cohorts

Date filters are inclusive Asia/Kolkata calendar dates. Timestamp filters use
the equivalent half-open UTC interval `[local start midnight, midnight after
local end date)`. The default is the latest 30 local calendar dates ending
today; a range may contain at most 366 dates. Reversed ranges and unsupported
groupings return 422. `daily`, `weekly` (Monday start), and `monthly` (first day)
periods are supported. Trend responses include observed periods only; they do
not fill absent periods with zero because historical database coverage is not
known.

Metrics use distinct time bases, stated in `data_quality`:

- Listing creation counts use `FoodListing.created_at`.
- Supply history trends use `InventoryMovement.created_at`.
- Booking totals and completed booking value use `Booking.booking_date` and
  the booking's **current** status. Status transition timestamps do not exist,
  so these are booking creation cohorts reclassified by present status, not
  historical status snapshots or completion-date trends.
- Rescue cohorts use listings whose trusted `pickup_date` falls in the
  selected local date range. Their full recorded inventory movement history
  and all associated bookings' current statuses are used, regardless of when
  those movements or bookings were recorded.
- Undated legacy listings do not enter pickup-date or potential-waste cohorts.
  Missing pickup-date coverage is reported separately for listings created in
  the selected range.

### Metric definitions and safeguards

For each pickup-date listing cohort, the earliest recorded
`initial_stock` movement (lowest movement ID) is the authoritative initial
stock quantity. Additional supply is the sum of positive manual adjustments;
negative manual adjustments are reported separately and reduce net adjusted
supply. Booking reservations and cancellation restorations are excluded from
supply. Duplicate initial movements count once and are flagged. Missing or
duplicate initial movements, or a lifetime movement sum that does not equal
current `available_quantity`, make documented supply incomplete. Incomplete
cohort supply is `null` and the rescue rate is unavailable. Current
`available_quantity` is never used as historical supply.

Total booking counts and quantities include every recorded booking created in
the date range, regardless of its current status. Status breakdowns are
mutually exclusive and use current states. Active reserved quantity includes
pending, confirmed, and ready-for-pickup. Completed booking quantity is the
collected-food proxy; cancelled and no-show bookings are excluded from it.
Cancelled bookings restore inventory in the existing lifecycle and that
restoration is not new supply. No-show quantities remain a separate indicator.

Food rescue rate is `current completed quantity for the pickup-date listing
cohort / (initial stock + positive manual adjustments - negative manual
adjustments)` when the denominator is complete and positive. The rate is not
clamped: a value above 100% remains visible and is flagged as a
reconciliation problem. It is a collected-food proxy and does not prove that
food otherwise would have been discarded.

Potential-waste metrics are deliberately separate and are only evaluated for
pickup windows that have expired in Asia/Kolkata:

- `uncollected_available_stock_units`: current unreserved listing stock.
- `unresolved_expired_reservation_units`: quantities in pending, confirmed,
  or ready-for-pickup bookings.
- `expired_no_show_booking_units`: quantities currently marked no-show.

The endpoint does not combine these into a potential-waste total. Completed
units are excluded. Cancelled bookings are not counted separately because
their quantity has been restored into available stock by the booking
lifecycle; this avoids counting the same units twice. Future pickup stock is
excluded. Undated listings are excluded rather than assigned an inferred
expiry. Negative manual adjustments are not classified as waste. These
indicators do not verify physical disposal, food condition, or safety.

Completed booking value and student expenditure use stored `total_amount`;
average paid unit price uses stored `unit_price` weighted by completed
quantity. They are booking values, not verified payment settlements or
restaurant revenue. The schema has no historical regular-price snapshot, so
verified historical student savings are `null`. No mutable current listing
price is substituted. Amounts use the app's shared currency convention; there
is no stored currency code.

Food quantities are the only impact unit. No kilograms, carbon, water, or
environmental savings are calculated. Platform summaries include every
currently recorded restaurant profile, including currently suspended or
unapproved profiles, to preserve historical activity; current approval state
is included in the restaurant breakdown. Platform rescue rate uses the
platform numerator and denominator totals, never an unweighted average of
restaurant rates. Category breakdowns use the listing's current category and
are therefore not historical category snapshots.

### Endpoints

```text
GET /ai/analytics/waste/summary?start_date=2026-12-01&end_date=2026-12-05&group_by=daily&limit=50&offset=0
GET /ai/analytics/waste/restaurants/4?start_date=2026-12-01&end_date=2026-12-05&group_by=weekly
GET /ai/analytics/waste/trends?start_date=2026-12-01&end_date=2026-12-05&group_by=monthly&restaurant_id=4
GET /ai/analytics/waste/restaurants/4/trends?start_date=2026-12-01&end_date=2026-12-05&group_by=daily
```

The platform summary and platform trends require an administrator. Restaurant
summary and trend endpoints allow the owning restaurant partner or an
administrator. Other owners receive 404 for restaurant IDs; students and
event organizers receive 403. Summary `limit`/`offset` paginate the platform
restaurant breakdown (up to 100 rows); category breakdowns are bounded to the
same limit. Trend queries may filter by restaurant only for administrators.

Example empty-database platform response shape:

```json
{
  "scope": "platform",
  "restaurant_id": null,
  "restaurant_name": null,
  "generated_at": "2026-12-05T16:00:00+05:30",
  "period": {"start_date": "2026-12-01", "end_date": "2026-12-05", "timezone": "Asia/Kolkata", "group_by": null},
  "metrics": {
    "listing_count": 0,
    "current_remaining_stock_units": 0,
    "initial_stock_units": 0,
    "documented_supply_units": 0,
    "collected_quantity_units": 0,
    "food_rescue_rate": null,
    "food_rescue_rate_status": "unavailable_zero_or_negative_supply",
    "uncollected_available_stock_units": 0,
    "unresolved_expired_reservation_units": 0,
    "combined_potential_waste_units": null,
    "completed_booking_value": "0.00",
    "verified_historical_student_savings": null,
    "total_participating_restaurants": 0,
    "restaurants_with_food_rescue_activity": 0
  },
  "data_quality": {
    "source": "operational PostgreSQL-compatible SQLAlchemy database records",
    "timezone": "Asia/Kolkata",
    "completion_timestamp_available": false,
    "historical_regular_price_snapshot_available": false,
    "supply_totals_complete": true,
    "synthetic_data_used": false,
    "environmental_impact_metrics_available": false
  },
  "trends": [],
  "restaurant_breakdown": [],
  "category_breakdown": []
}
```

A populated restaurant response for the test cohort illustrates the returned
metric meanings (one expired and one future pickup listing; records shown are
not production data):

```json
{
  "scope": "restaurant",
  "metrics": {
    "listing_count": 2,
    "current_remaining_stock_units": 13,
    "initial_stock_units": 15,
    "additional_supply_units": 5,
    "negative_manual_adjustment_units": 2,
    "net_adjusted_supply_units": 18,
    "documented_supply_units": 18,
    "collected_quantity_units": 2,
    "food_rescue_rate": 0.111111,
    "total_booking_count": 4,
    "active_reserved_quantity_units": 2,
    "cancelled_booking_count": 1,
    "no_show_booking_count": 1,
    "uncollected_available_stock_units": 8,
    "unresolved_expired_reservation_units": 2,
    "expired_no_show_booking_units": 1,
    "combined_potential_waste_units": null,
    "completed_booking_value": "12.00",
    "verified_historical_student_savings": null
  },
  "data_quality": {
    "supply_totals_complete": true,
    "historical_completion_timestamps_available": false,
    "historical_regular_price_snapshot_available": false,
    "synthetic_data_used": false
  }
}
```

### Verification and Module 8 integration

Manual verification: call the platform endpoints as an admin and compare
aggregates with inventory movement and booking records. Try each restaurant
endpoint as its owner, another partner, an admin, a student, and an event
organizer. Include an expired listing with remaining stock, a future listing,
a no-show, a cancellation that restored stock, a legacy undated listing, and a
listing with missing/duplicate initial movements. Confirm that values are
reported as separate indicators, incomplete supply yields a null rescue rate,
and database records are unchanged.

Module 8 should reuse `analytics_dates.py` for date validation and the
aggregation functions in `waste_analytics_service.py` for inventory, status,
cohort, and financial evidence. Keep new predictive or reporting layers
separate from these operational facts, preserve their cohort and data-quality
labels, and do not replace missing historical values with synthetic records.

Limitations: completion times, status history, payment settlement, regular
price snapshots, physical disposal, food weights, and environmental conversion
factors are absent. These metrics describe recorded quantities and current
states only; they are not a complete historical waste ledger.

## Phase 3 Module 8: Administrator Analytics Dashboard APIs

The `/ai/analytics/admin` APIs are read-only and administrator-only. They use
SQL aggregate queries over current operational records and reuse the Module 7
`analytics_dates.py`, `waste_analytics_service.py`, and
`model_monitoring_service.py`. They do not call the application's own HTTP
endpoints, mutate records, expose user/contact/report/quotation details, or
train models. Existing `/api/admin/*` management routes remain separate.

All date-filtered endpoints use inclusive Asia/Kolkata calendar dates, default
to the latest 30 dates ending today, and cap ranges at 366 dates. Timestamp
filters are converted to half-open UTC intervals. User, restaurant, listing,
booking, event, request, quote, order, and audit series use their stored
creation/submission timestamp, as identified below. Event schedules use
`event_date`. Booking and event-order status metrics use each record's current
status; no historical status or completion snapshots are inferred.

### Endpoint map

| Endpoint | Dashboard cards/charts | Date basis |
| --- | --- | --- |
| `GET /ai/analytics/admin/overview` | Current platform KPIs, date-filtered activity, finance, Module 7 rescue metrics, operational indicators, model status | Per-metric timestamp/cohort labels in response |
| `GET /ai/analytics/admin/trends` | User and restaurant registration, listing/booking/event/quote activity, completed booking values, food-rescue cohort charts | Registration/creation/submission timestamps plus separate pickup-date rescue cohorts |
| `GET /ai/analytics/admin/restaurants` | Paginated restaurant approval and aggregate performance table | Current approval/listing state; bookings by `booking_date`; event orders by `created_at`; rescue by Module 7 pickup cohort |
| `GET /ai/analytics/admin/events` | Event statuses/budgets/attendees, quotation pipeline, event orders and scheduled-event chart | Events by `created_at`, schedule by `event_date`, requests by `created_at`, quotes by `submission_date`, orders by `created_at` |
| `GET /ai/analytics/admin/models` | Demand/surplus artifact status and rule/heuristic algorithm cards | Current fixed-path model registry metadata; no date filter |

Date filters are supported by overview, trends, restaurants, and events.
Trends support `group_by=daily|weekly|monthly` (default `daily`); event
analytics may optionally include `group_by` for scheduled-event trends.
Restaurant analytics support optional `restaurant_id`, `limit` (1–100,
default 50), and `offset` (0–10000). Trends can optionally filter restaurant
listing, booking, quotation, and Module 7 rescue series; user/restaurant
registration and platform event series remain platform-wide. Event analytics'
`restaurant_id` filters student listing-booking financials, quotation
requests/quotes, and event orders, while campus-event totals remain
platform-wide. The models endpoint reports current metadata and accepts no
date parameters.

### Metric definitions

- User totals and role distribution are current counts for student,
  restaurant-partner, event-organizer, and admin roles. New registrations use
  `users.created_at`. `is_active` is reported only as current enabled/disabled
  account state, not evidence of product activity. Login, retention, DAU, and
  MAU are unavailable.
- Restaurant profile totals and approval distribution use the current
  `approved`, `pending`, `rejected`, and `suspended` values. Profile
  registrations use `restaurant_profiles.created_at`. Listing/booking activity
  is reported separately from approval state; current suspension does not
  erase prior activity. Restaurant tables are paginated and omit owner details.
- Listing totals/status/categories/current available quantity describe current
  database state. Listing creation uses `food_listings.created_at`. Valid
  pickup date count requires a non-null date and a valid same-day time window;
  missing dates are counted separately. Elapsed pickup windows follow
  Asia/Kolkata date/end-time rules. Stored `expired` status and elapsed-window
  count can overlap and are not added together. Current quantity is not
  historical supply; supply/rescue comes from Module 7 inventory movements.
- Booking counts/quantities use all records created in the selected
  `booking_date` interval, split by current `pending`, `confirmed`,
  `ready_for_pickup`, `completed`, `cancelled`, and `no_show` statuses. Completed
  value sums stored `total_amount` only for currently completed booking
  records. No joins to multiple movement rows are used for booking totals.
- Event totals, expected attendees, and declared budgets describe records and
  current event statuses. Creation cohorts use `campus_events.created_at`;
  upcoming status uses scheduled `event_date`. Expected attendees are not
  actual attendance and declared budget is not expenditure.
- Requests use their `created_at`; quotes use `submission_date`; event orders
  use `created_at`. Request, quote, and order status distributions are separate.
  Quote amounts are not added as transaction values. Completed event-order
  value sums `EventOrder.total_amount` for records currently completed. It is
  not a completion-date measure.
- Financial summaries reuse Module 7 completed student booking value and
  average, and add completed event-order value from the event-order creation
  cohort. A combined value is provided because bookings and event orders are
  separate tables, use the same application currency convention, and are
  filtered to the same selected interval. It is a stored transaction-value
  total, not verified revenue, settlement, or profit. The database has no
  currency code or historical regular-price snapshot; verified savings is
  unavailable.
- Food supply, collected units, rescue rate, expired available stock,
  unresolved reservations, no-shows, trends, and quality flags come directly
  from Module 7 without recomputation here. Rescue rate remains a ratio, not a
  percentage. Unsupported combined waste, disposal, weight, and environmental
  metrics remain null/unavailable.
- Reports expose only aggregate `pending`, `under_review`, `resolved`, and
  `rejected` counts. Audit analytics expose counts only; descriptions and
  target details remain private.

Trend series are chart-ready and chronologically ordered. Daily, Monday-start
weekly, and monthly grouping uses local calendar periods. No absent period is
filled with zero: the response uses `null` where another series has a period
but this series has no observed record, and includes a data-quality note.
Completed-value trends are booking creation cohorts currently marked
completed. Food-rescue trend points retain the Module 7 pickup-date cohort
definition, with documented supply and collected units from the same listings.

### AI model monitoring

The model endpoint reports demand and surplus artifacts separately for
`actual` and `synthetic` registry sources. It reads only `metadata.json` from
fixed registry directories, validates known fields/version/source/date ranges,
sample counts, features, baseline/comparison metrics, and demonstration label,
and checks whether the artifact file exists. It never deserializes joblib
files, trains a model, returns filesystem paths, or silently substitutes a
synthetic artifact for an actual artifact. `metadata_valid`,
`artifact_available`, `availability_status`, and `operational_readiness` are
separate fields; artifact presence does not certify its binary integrity or
operational quality. Synthetic metrics are explicitly `demonstration_only`
and must not be shown as real-world accuracy. Malformed metadata marks only
that model unavailable; other model cards still return.

Pricing is reported as the configured rule-based policy (time/inventory bands,
price floor, and forecast switch). Student recommendations report configured
content-based weighted ranking and cold-start policy; event matching reports
its evidence-weighted heuristic and bounded candidate policy. These are not
trained model artifacts, so their training counts and evaluation metrics are
null, not fabricated.

### Example response shapes

Overview excerpt:

```json
{
  "period": {"start_date": "2026-12-01", "end_date": "2026-12-05", "timezone": "Asia/Kolkata"},
  "current_platform_totals": {
    "users": {"current_registered_users": 0, "current_users_by_role": {"student": 0, "restaurant_partner": 0, "event_organizer": 0, "admin": 0}},
    "restaurants": {"current_total_profiles": 0, "current_approval_status_distribution": {"approved": 0, "pending": 0, "rejected": 0, "suspended": 0}},
    "food_listings": {"current_total_listings": 0, "current_available_quantity_units": 0},
    "bookings": {"current_total_booking_count": 0, "current_status_distribution": {"pending": 0, "confirmed": 0, "ready_for_pickup": 0, "completed": 0, "cancelled": 0, "no_show": 0}}
  },
  "financial_analytics": {"completed_student_booking_value": "0.00", "completed_event_order_value_in_created_cohort": "0.00", "verified_historical_student_savings": null},
  "data_quality": {"synthetic_platform_records_used": false, "model_artifacts_deserialized": false, "training_performed": false}
}
```

Model monitoring excerpt:

```json
{
  "model_name": "demand_forecasting",
  "model_version": "demand-forecast-v1",
  "model_type": "random_forest",
  "dataset_source": "synthetic",
  "artifact_available": true,
  "metadata_valid": true,
  "demonstration_only": true,
  "operational_readiness": "demonstration_only",
  "baseline_model_type": "historical_mean",
  "selected_metrics": {"mae": 4.32, "rmse": 5.45, "r2": -0.085, "scored_samples": 109}
}
```

The model values above are illustrative. The endpoint returns the validated
metadata from the local registry rather than these example numbers.

### Authorization and verification

All five endpoints require an administrator role. Unauthenticated users,
students, restaurant partners, and event organizers are denied. Manual checks:

1. Call each endpoint as an admin with no records and verify supported counts
   are zero while unsupported metrics remain null.
2. Add records in every booking/event/quote status and compare current totals
   with selected creation cohorts; verify cancelled bookings and quotation
   amounts do not inflate completed transaction value.
3. Check restaurant pagination and confirm owner contact fields, user emails,
   hashes, report descriptions, and quotation terms are absent.
4. Check daily/weekly/monthly trends across an Asia/Kolkata midnight boundary;
   verify no missing period is represented as a confirmed zero.
5. Check actual and synthetic model cards separately. Corrupt or remove one
   metadata/artifact file and confirm only that model reports unavailable.
   Confirm model binaries are not deserialized and no training starts.
6. Compare food-rescue figures with Module 7 and verify all database rows are
   unchanged after each dashboard request.

Module 10 can map the overview sections to KPI cards, trends to charts,
restaurants to a paginated table, events to the event/quotation panel, and
models to a monitoring panel. The dashboard should retain each metric's time
basis, current-status caveat, `null` state, synthetic label, and advisory
limitations. This module makes no frontend changes.

Limitations: completion timestamps, historical status snapshots, login
telemetry, payment settlement, actual attendance, and currency codes are not
stored. Model file presence is checked without testing binary integrity. These
responses summarize stored operational facts and current states; they are not
historical snapshots or proof of business outcomes.
# Phase 3 Module 9: Model Evaluation

The reproducible evaluation architecture, targets, leakage controls, chronological selection protocol, metric definitions, artifact integrity behavior, limitations, and Module 10 guidance are documented in [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md).

Run from `backend/`:

```powershell
python -m scripts.evaluate_models --source synthetic --seed 7
python -m scripts.evaluate_models --source actual --seed 7
```

Reports are written to `evaluation_reports/synthetic/` and `evaluation_reports/actual/` as JSON and Markdown. They are source-separated and ignored by git because actual reports can contain operational aggregate data. Evaluation does not overwrite artifacts. Train artifacts only through the explicit `scripts.train_demand_model` and `scripts.train_surplus_model` commands. See the methodology document for the local authenticated four-role API smoke-test workflow.

The CLI prints elapsed progress for data loading, audits, split/training/validation/test/horizon stages, and report writing. Inference batches restaurants per date and remains recursive between dates. The supplied synthetic evaluation completed in about 8.7 seconds in the local Windows virtual environment; the controlled inference comparison and its limits are recorded in `docs/MODEL_EVALUATION.md`.

## Phase 3, Module 10: Frontend integration

The frontend role pages consume the Phase 3 APIs through the shared bearer-token
client. Routes, local setup, source labeling, date handling, verification
commands, and the four-role smoke-test checklist are documented in
[`../frontend/README.md`](../frontend/README.md). The client does not use
synthetic forecasts for operational pricing or event matching. Dashboard
charts preserve null periods as missing observations. Authenticated browser
verification requires local role accounts and is not inferred from backend
unit tests or a successful production build.

## Phase 3 local demonstration

See [`docs/PHASE3_DEMO_GUIDE.md`](docs/PHASE3_DEMO_GUIDE.md) for the opt-in
local-only walkthrough. It creates a separate loopback PostgreSQL database
named `campussaver_demo_db`, stores generated local credentials only in ignored
`.env.demo`, seeds clearly labeled demonstration records idempotently, and
keeps synthetic CSV datasets and artifacts out of PostgreSQL. It includes the
four-role UI run, API verification, generated report paths, measured synthetic
metrics, and limitations. Do not use this workflow against the shared or
operational `campussaver_db`.

From `backend/`, the safe setup is:

```powershell
.\.venv\Scripts\python.exe -m scripts.init_demo_environment --allow-local-demo
.\.venv\Scripts\python.exe -m scripts.seed_demo_data --allow-local-demo
.\.venv\Scripts\python.exe -m scripts.generate_synthetic_data --rows 1000 --seed 7
.\.venv\Scripts\python.exe -m scripts.train_demand_model --source synthetic
.\.venv\Scripts\python.exe -m scripts.train_surplus_model --source synthetic
.\.venv\Scripts\python.exe -m scripts.evaluate_models --source synthetic --seed 7
.\.venv\Scripts\python.exe -m scripts.run_demo_api --port 8001
```

In a second backend terminal, run
`python -m scripts.verify_phase3 --allow-local-demo --base-url http://127.0.0.1:8001`.
The generated API report is ignored at `evaluation_reports/demo/`. Generated
evaluation reports remain separated at `evaluation_reports/synthetic/` and
`evaluation_reports/actual/`. Only explicit `--source synthetic` training
commands write synthetic artifact directories; no actual artifact is replaced.
