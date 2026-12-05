"""Authenticated, read-only smoke verification for all Phase 3 AI endpoints."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.demo_support import DEMO_ACCOUNTS, BACKEND_ROOT, load_demo_environment


def _table_counts() -> dict[str, int]:
    from sqlalchemy import create_engine, text
    engine = create_engine(os.environ["DATABASE_URL"])
    tables = ("users", "restaurant_profiles", "food_listings", "inventory_movements", "bookings",
              "campus_events", "quotation_requests", "restaurant_quotations", "event_orders")
    try:
        with engine.connect() as connection:
            return {table: int(connection.execute(text(f'SELECT count(*) FROM "{table}"')).scalar_one()) for table in tables}
    finally:
        engine.dispose()


class LocalHttpClient:
    def __init__(self, base: str):
        self.base = base

    def request(self, method: str, path: str, *, params=None, json_body=None, headers=None):
        query = urllib.parse.urlencode(params or {})
        url = self.base + path + ("?" + query if query else "")
        data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
        request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})}, method=method)
        try:
            response = urllib.request.urlopen(request, timeout=20)
            status, body = response.status, response.read()
        except urllib.error.HTTPError as exc:
            status, body = exc.code, exc.read()
        class Result:
            def json(self):
                return json.loads(body.decode("utf-8"))
        result = Result()
        result.status_code = status
        result.body = body
        return result

    def get(self, path, *, params=None, headers=None):
        return self.request("GET", path, params=params, headers=headers)

    def post(self, path, *, json=None, headers=None):
        return self.request("POST", path, json_body=json, headers=headers)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-local-demo", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    if not args.allow_local_demo:
        parser.error("refusing to use demo identities without --allow-local-demo")
    load_demo_environment(require_accounts=True)
    from dotenv import dotenv_values
    values = dotenv_values(BACKEND_ROOT / ".env.demo")
    base = args.base_url.rstrip("/")
    report = {"database": "campussaver_demo_db", "base_url": base, "endpoints": [], "authorization_checks": [], "read_only": None}
    try:
        client = LocalHttpClient(base)
        if True:
            tokens = {}
            for key, spec in DEMO_ACCOUNTS.items():
                response = client.post("/auth/login", json={"email": spec["email"], "password": values[spec["password_env"]]})
                if response.status_code != 200:
                    raise RuntimeError(f"Login failed for configured demo role {key}: HTTP {response.status_code}")
                tokens[key] = response.json()["access_token"]

            endpoints = [
                ("demand forecast", "/ai/demand/forecast", "restaurant_north", {"restaurant_id": 1, "start_date": (date.today()+timedelta(days=1)).isoformat(), "horizon": 7, "source": "synthetic"}),
                ("demand model info", "/ai/demand/model-info", "restaurant_north", {"restaurant_id": 1, "source": "synthetic"}),
                ("surplus forecast", "/ai/surplus/forecast", "restaurant_north", {"restaurant_id": 1, "start_date": (date.today()+timedelta(days=1)).isoformat(), "horizon": 7, "source": "synthetic"}),
                ("surplus model info", "/ai/surplus/model-info", "restaurant_north", {"restaurant_id": 1, "source": "synthetic"}),
                ("dynamic pricing", "/ai/pricing/recommendation/1", "restaurant_north", None),
                ("student recommendations", "/ai/recommendations/student", "student_personalized", {"campus_location": "North Campus", "limit": 10, "offset": 0}),
                ("event restaurant matching", "/ai/events/2/restaurant-matches", "organizer", {"campus_location": "East Campus", "limit": 10, "offset": 0}),
                ("food rescue summary", "/ai/analytics/waste/summary", "admin", {"group_by": "daily", "limit": 10, "offset": 0}),
                ("restaurant food rescue summary", "/ai/analytics/waste/restaurants/1", "restaurant_north", {"group_by": "daily"}),
                ("food rescue trends", "/ai/analytics/waste/trends", "admin", {"group_by": "daily"}),
                ("restaurant food rescue trends", "/ai/analytics/waste/restaurants/1/trends", "restaurant_north", {"group_by": "daily"}),
                ("admin overview", "/ai/analytics/admin/overview", "admin", None),
                ("admin trends", "/ai/analytics/admin/trends", "admin", {"group_by": "daily"}),
                ("admin restaurant breakdown", "/ai/analytics/admin/restaurants", "admin", {"limit": 10, "offset": 0}),
                ("admin event analytics", "/ai/analytics/admin/events", "admin", {"group_by": "daily"}),
                ("admin model monitoring", "/ai/analytics/admin/models", "admin", None),
            ]
            before = client.get("/api/db-health")
            if before.status_code != 200:
                raise RuntimeError(f"Demo backend database health failed with HTTP {before.status_code}")
            counts_before = _table_counts()
            for name, path, role, params in endpoints:
                headers = {"Authorization": f"Bearer {tokens[role]}"}
                response = client.get(path, params=params, headers=headers)
                # Anonymous access must be rejected before endpoint data is exposed.
                anonymous = client.get(path, params=params)
                auth_result = {"endpoint": name, "anonymous_status": anonymous.status_code}
                report["authorization_checks"].append(auth_result)
                expected_anonymous = anonymous.status_code == 401
                try:
                    payload = response.json()
                except ValueError:
                    payload = None
                valid = response.status_code == 200
                if valid and name in {"demand forecast", "demand model info", "surplus forecast", "surplus model info"}:
                    model = payload.get("model", payload) if isinstance(payload, dict) else {}
                    valid = model.get("dataset_source") == "synthetic" and model.get("demonstration_only") is True
                    if "forecast" in name and valid:
                        forecasts = payload.get("forecasts", [])
                        key = "predicted_booked_quantity" if name == "demand forecast" else "predicted_surplus_quantity"
                        valid = len(forecasts) == 7 and all(float(row[key]) >= 0 for row in forecasts)
                if valid and name == "dynamic pricing":
                    valid = payload.get("advisory_only") is True and float(payload["recommended_discounted_price"]) <= float(payload["current_discounted_price"])
                if valid and name == "student recommendations":
                    valid = payload.get("strategy") == "personalized" and payload.get("sufficient_booking_history") is True
                report["endpoints"].append({"name": name, "path": path, "role": DEMO_ACCOUNTS[role]["role"], "status_code": response.status_code,
                    "schema_shape": "object" if isinstance(payload, dict) else type(payload).__name__,
                    "authorization_pass": expected_anonymous, "pass": bool(valid and expected_anonymous),
                    "detail": None if valid else (payload.get("detail") if isinstance(payload, dict) else "response did not match expected contract")})

            # Verify isolation with representative cross-tenant requests.
            for name, path, role, params, expected in [
                ("cross-restaurant pricing", "/ai/pricing/recommendation/1", "restaurant_central", None, 404),
                ("student cannot view event matches", "/ai/events/1/restaurant-matches", "student_cold", None, 403),
                ("restaurant cannot view admin analytics", "/ai/analytics/admin/overview", "restaurant_north", None, 403),
                ("organizer cannot view admin analytics", "/ai/analytics/admin/models", "organizer", None, 403),
            ]:
                result = client.get(path, params=params, headers={"Authorization": f"Bearer {tokens[role]}"})
                report["authorization_checks"].append({"endpoint": name, "expected": expected, "actual": result.status_code, "pass": result.status_code == expected})

            # Actual model source stays separate and is expected to be unavailable in this demo installation.
            actual = client.get("/ai/demand/model-info", params={"restaurant_id": 1, "source": "actual"}, headers={"Authorization": f"Bearer {tokens['restaurant_north']}"})
            report["actual_model_source"] = {"status_code": actual.status_code, "unavailable_as_expected": actual.status_code == 503}
            counts_after = _table_counts()
            report["read_only"] = {"before": counts_before, "after": counts_after, "pass": counts_before == counts_after}
    except Exception as exc:
        report["fatal_error"] = f"{type(exc).__name__}: {exc}"
        print(json.dumps(report, indent=2))
        return 2

    output_dir = ROOT / "evaluation_reports" / "demo"
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "phase3-api-verification.json"
    target.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    endpoint_passes = sum(bool(row["pass"]) for row in report["endpoints"])
    auth_checks = report["authorization_checks"]
    auth_passes = sum(row.get("pass", row.get("anonymous_status") == 401) for row in auth_checks)
    success = endpoint_passes == len(report["endpoints"]) and auth_passes == len(auth_checks) and report.get("actual_model_source", {}).get("unavailable_as_expected") and report.get("read_only", {}).get("pass")
    print(json.dumps({"status": "passed" if success else "failed", "endpoint_passes": f"{endpoint_passes}/{len(report['endpoints'])}",
        "authorization_passes": f"{auth_passes}/{len(auth_checks)}", "read_only": report.get("read_only", {}).get("pass"), "actual_model_source": report.get("actual_model_source"), "report": str(target.relative_to(ROOT))}, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
