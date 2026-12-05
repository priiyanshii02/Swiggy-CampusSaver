"""Safety helpers shared by the opt-in, local-only demo commands."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote

from dotenv import dotenv_values
from sqlalchemy.engine import URL, make_url


BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEMO_ENV_PATH = BACKEND_ROOT / ".env.demo"
DEMO_DATABASE_NAME = "campussaver_demo_db"
DEMO_API_URL = "http://127.0.0.1:8000"

DEMO_ACCOUNTS = {
    "student_cold": {
        "email": "demo.student.cold@campussaver.example",
        "name": "[DEMO] Student New to CampusSaver",
        "role": "student",
        "password_env": "DEMO_STUDENT_COLD_PASSWORD",
    },
    "student_personalized": {
        "email": "demo.student.personalized@campussaver.example",
        "name": "[DEMO] Student with Meal History",
        "role": "student",
        "password_env": "DEMO_STUDENT_PERSONALIZED_PASSWORD",
    },
    "restaurant_north": {
        "email": "demo.restaurant.north@campussaver.example",
        "name": "[DEMO] North Campus Restaurant Partner",
        "role": "restaurant_partner",
        "password_env": "DEMO_RESTAURANT_NORTH_PASSWORD",
    },
    "restaurant_central": {
        "email": "demo.restaurant.central@campussaver.example",
        "name": "[DEMO] Central Campus Restaurant Partner",
        "role": "restaurant_partner",
        "password_env": "DEMO_RESTAURANT_CENTRAL_PASSWORD",
    },
    "restaurant_east": {
        "email": "demo.restaurant.east@campussaver.example",
        "name": "[DEMO] East Campus Restaurant Partner",
        "role": "restaurant_partner",
        "password_env": "DEMO_RESTAURANT_EAST_PASSWORD",
    },
    "organizer": {
        "email": "demo.organizer@campussaver.example",
        "name": "[DEMO] Campus Event Organizer",
        "role": "event_organizer",
        "password_env": "DEMO_ORGANIZER_PASSWORD",
    },
    "admin": {
        "email": "demo.admin@campussaver.example",
        "name": "[DEMO] CampusSaver Administrator",
        "role": "admin",
        "password_env": "DEMO_ADMIN_PASSWORD",
    },
}

RESTAURANT_DATA = {
    "restaurant_north": {
        "name": "[DEMO] North Campus Kitchen",
        "description": "[DEMO] Vegetarian rice bowls, biryani, and hearty North Campus meals.",
        "campus_location": "North Campus",
        "address": "[DEMO] Pickup counter, North Campus",
    },
    "restaurant_central": {
        "name": "[DEMO] Central Campus Bakery & Cafe",
        "description": "[DEMO] Fresh sandwiches, muffins, bakery treats, and quick cafe meals.",
        "campus_location": "Central Campus",
        "address": "[DEMO] Cafe counter, Central Campus",
    },
    "restaurant_east": {
        "name": "[DEMO] East Campus Dosa House",
        "description": "[DEMO] South Indian dosa, idli, snacks, and vegetarian campus favourites.",
        "campus_location": "East Campus",
        "address": "[DEMO] Pickup window, East Campus",
    },
}


def validate_demo_database_url(database_url: str) -> URL:
    """Accept only the explicitly named local demonstration PostgreSQL DB."""
    try:
        url = make_url(database_url)
    except (TypeError, ValueError) as exc:
        raise ValueError("A valid CAMPUSSAVER_DEMO_DATABASE_URL is required") from exc
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("The demo database must use PostgreSQL")
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Demo data can only be written to a loopback PostgreSQL host")
    if url.database != DEMO_DATABASE_NAME:
        raise ValueError(f"Demo database must be named {DEMO_DATABASE_NAME}")
    return url


def load_demo_environment(*, require_accounts: bool = False) -> URL:
    """Load ignored local demo secrets and point the app only at the demo DB."""
    if not DEMO_ENV_PATH.is_file():
        raise RuntimeError(
            "Local demo credentials are not configured. Copy demo.env.example "
            "to .env.demo or run scripts.init_demo_environment first."
        )
    values = dotenv_values(DEMO_ENV_PATH)
    database_url = values.get("CAMPUSSAVER_DEMO_DATABASE_URL")
    url = validate_demo_database_url(database_url or "")
    secret_key = values.get("CAMPUSSAVER_DEMO_SECRET_KEY")
    if not secret_key or len(secret_key) < 32:
        raise RuntimeError("CAMPUSSAVER_DEMO_SECRET_KEY must contain at least 32 characters")
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    os.environ["SECRET_KEY"] = secret_key
    os.environ["APP_NAME"] = "Swiggy CampusSaver Local Demo"
    os.environ["CORS_ORIGINS"] = ",".join(
        f"{host}:{port}"
        for port in (5173, 5174, 5175, 5176)
        for host in ("http://localhost", "http://127.0.0.1")
    )
    if require_accounts:
        missing = [
            spec["password_env"]
            for spec in DEMO_ACCOUNTS.values()
            if not values.get(spec["password_env"])
        ]
        if missing:
            raise RuntimeError("Missing local demo account password settings: " + ", ".join(missing))
        for spec in DEMO_ACCOUNTS.values():
            os.environ[spec["password_env"]] = str(values[spec["password_env"]])
    os.environ["CAMPUSSAVER_DEMO_API_URL"] = values.get("CAMPUSSAVER_DEMO_API_URL") or DEMO_API_URL
    return url


def create_local_demo_database(url: URL) -> bool:
    """Create the named demo DB if absent; never drop or alter another DB."""
    from sqlalchemy import create_engine, text

    admin_url = url.set(database="postgres")
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    created = False
    try:
        with engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": DEMO_DATABASE_NAME},
            ).first()
            if not exists:
                identifier = engine.dialect.identifier_preparer.quote(DEMO_DATABASE_NAME)
                connection.exec_driver_sql(f"CREATE DATABASE {identifier}")
                created = True
    finally:
        engine.dispose()
    return created
