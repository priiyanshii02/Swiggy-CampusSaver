"""Create local-only demo settings without revealing the existing DB secret."""

from __future__ import annotations

import argparse
import secrets
import string
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from scripts.demo_support import BACKEND_ROOT, DEMO_ACCOUNTS, DEMO_ENV_PATH, DEMO_DATABASE_NAME


def _dotenv_value(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#_-"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-local-demo", action="store_true", help="Acknowledge this creates isolated local demo settings")
    args = parser.parse_args()
    if not args.allow_local_demo:
        parser.error("refusing: pass --allow-local-demo explicitly")
    if DEMO_ENV_PATH.exists():
        parser.error("backend/.env.demo already exists; it was left unchanged")

    base_env_path = BACKEND_ROOT / ".env"
    values = dotenv_values(base_env_path)
    raw_url = values.get("DATABASE_URL")
    if not raw_url:
        parser.error("backend/.env must contain a local DATABASE_URL; no value was displayed")
    try:
        base_url = make_url(raw_url)
    except (TypeError, ValueError):
        parser.error("backend/.env DATABASE_URL is invalid; no value was displayed")
    if base_url.drivername not in {"postgresql", "postgresql+psycopg"} or base_url.host not in {"localhost", "127.0.0.1", "::1"}:
        parser.error("only a loopback PostgreSQL connection may be used to initialize the demo DB")
    demo_url = base_url.set(database=DEMO_DATABASE_NAME)

    lines = [
        f"CAMPUSSAVER_DEMO_DATABASE_URL={_dotenv_value(demo_url.render_as_string(hide_password=False))}",
        f"CAMPUSSAVER_DEMO_SECRET_KEY={_dotenv_value(secrets.token_urlsafe(48))}",
        'CAMPUSSAVER_DEMO_API_URL="http://127.0.0.1:8000"',
    ]
    for account in DEMO_ACCOUNTS.values():
        lines.append(f"{account['password_env']}={_dotenv_value(_password())}")
    DEMO_ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Created ignored local demo settings at {DEMO_ENV_PATH.name}; credentials were not displayed.")
    print(f"Database target: loopback PostgreSQL database {DEMO_DATABASE_NAME}.")
    print("Use scripts.seed_demo_data --allow-local-demo to initialize the isolated database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
