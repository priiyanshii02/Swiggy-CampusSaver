# CampusSaver frontend

The frontend is a React/Vite client for the existing FastAPI service. Phase 3
pages call the authenticated API through `src/services/api.js`; they do not
contain fallback predictions or fabricated operational totals.

## Local setup

From `frontend/`:

```powershell
npm ci
$env:VITE_API_URL = "http://localhost:8000"
npm run dev
```

The backend must be running and the local accounts must be created through the
existing authentication workflow. The API client reads the existing access
token from browser storage and sends it as a bearer token. Never paste tokens
into source files or reports.

## Phase 3 routes

| Role | Route | API-backed content |
| --- | --- | --- |
| Student | `/student-dashboard` and `/student-recommendations` | Personalized meal suggestions, explicit filters, scores and explanations |
| Restaurant partner | `/restaurant/demand` | Demand forecasts and model metadata; actual/synthetic source is explicit |
| Restaurant partner | `/restaurant/surplus` | Listed-supply forecasts and model metadata |
| Restaurant partner | `/restaurant/waste` | Module 7 inventory and rescue metrics, with source date/group filters |
| Event organizer | Event details | Restaurant match candidates and evidence for the organizer's own open event |
| Restaurant partner | `/restaurant-dashboard` | Pickup date maintenance and advisory pricing; applying a price requires explicit confirmation |
| Administrator | `/admin/analytics` | Operational overview, trends, restaurant and event aggregates, model-monitoring metadata |

Role routing uses the existing `ProtectedRoute` and backend authorization.
The frontend is not an authorization boundary: the API enforces access and
ownership. Analytics are read-only. Recommendation and matching scores are
rankings, not probabilities. Pricing is advisory and synthetic forecasts are
not passed into operational decisions. The pickup date uses a date-only input
in the Asia/Kolkata business timezone; old undated drafts can be edited, and a
listing cannot be published until its date is supplied.

## Verification

```powershell
npm test
npm run lint
npm run build
```

The built-in Node test runner verifies shared formatting and pickup-date
helpers. Lint and production build check the React source. They do not replace
authenticated browser checks. With the backend and four local role accounts,
sign in separately as a student, restaurant partner, event organizer, and
administrator and verify the routes in the table; also check denied cross-role
routes, empty API results, backend unavailable/retry states, filters, and
pagination. Do not include credentials in screenshots or reports.

No frontend test framework with a DOM renderer was present, so the small
dependency-free Node tests cover pure shared logic; manual authenticated UI
verification remains necessary.

For the complete four-role local demo, use the safe isolated setup in
[`../backend/docs/PHASE3_DEMO_GUIDE.md`](../backend/docs/PHASE3_DEMO_GUIDE.md).
Set `VITE_API_URL` to the demo backend URL before starting Vite. Demo passwords
are generated into ignored `backend/.env.demo` and must be retrieved locally;
they are not included in docs or source. Do not use operational accounts or
point demo seeding at the normal application database.

## Phase 3 API coverage

The following are the 16 Phase 3 AI/analytics endpoints. Each is connected to
the named page or intentionally represented through the existing consolidated
dashboard. All calls use the existing bearer token; backend authorization and
ownership checks remain authoritative.

| Backend endpoint | Access and relevant parameters | Frontend use |
| --- | --- | --- |
| `GET /ai/demand/forecast` | Partner (own restaurant) or admin; `restaurant_id`, `start_date`, `horizon`, `source` | Demand forecast page |
| `GET /ai/demand/model-info` | Partner (own restaurant) or admin; `restaurant_id`, `source` | Demand model metadata |
| `GET /ai/surplus/forecast` | Partner (own restaurant) or admin; `restaurant_id`, `start_date`, `horizon`, `source` | Surplus forecast page |
| `GET /ai/surplus/model-info` | Partner (own restaurant) or admin; `restaurant_id`, `source` | Surplus model metadata |
| `GET /ai/pricing/recommendation/{listing_id}` | Partner (own listing) or admin | Restaurant listing advisory-price panel |
| `GET /ai/recommendations/student` | Student; location, category, budget, pickup date, restaurant, limit/offset | Student dashboard and recommendations page; detail page continues through existing booking API |
| `GET /ai/events/{event_id}/restaurant-matches` | Event organizer (own event); location, restaurant, limit/offset | Event details; existing quotation route handles follow-up |
| `GET /ai/analytics/waste/summary` | Admin; date range, grouping, limit/offset | No separate page: admin overview reuses Module 7 definitions in consolidated analytics |
| `GET /ai/analytics/waste/restaurants/{restaurant_id}` | Owning partner or admin; date range, grouping | Restaurant food rescue analytics |
| `GET /ai/analytics/waste/trends` | Admin; date range, grouping, optional restaurant | No separate page: admin trends consume the same Module 7 cohort definitions |
| `GET /ai/analytics/waste/restaurants/{restaurant_id}/trends` | Owning partner or admin; date range, grouping | Restaurant trend chart |
| `GET /ai/analytics/admin/overview` | Admin; date range | Administrator overview |
| `GET /ai/analytics/admin/trends` | Admin; date range, grouping, optional restaurant | Administrator activity, rescue, and value trends |
| `GET /ai/analytics/admin/restaurants` | Admin; date range, optional restaurant, limit/offset | Paginated restaurant table |
| `GET /ai/analytics/admin/events` | Admin; date range, grouping, optional restaurant | Event and quotation aggregates |
| `GET /ai/analytics/admin/models` | Admin | Model-monitoring tab |

`GET /api/restaurant/profile` is an additional support endpoint (not one of
the 16 AI/analytics routes). It requires a restaurant-partner token, takes no
client-selected restaurant ID, and returns only that token's restaurant ID,
name, campus location, and approval status. Its isolated backend tests verify
the role restriction and response fields.
