import importlib.util
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from app.services.pickup_schedule import (LOCAL_TZ, local_pickup_datetime,
    pickup_deadline_expired, pickup_window_datetimes, validate_pickup_schedule)


class PickupDateTests(unittest.TestCase):
    def test_schedule_validation_for_past_same_day_future_and_timezone(self):
        now = datetime(2026, 12, 5, 10, 0, tzinfo=LOCAL_TZ)
        with self.assertRaisesRegex(ValueError, "today or a future"):
            validate_pickup_schedule(date(2026, 12, 4), time(11), time(12), now)
        with self.assertRaisesRegex(ValueError, "already expired"):
            validate_pickup_schedule(date(2026, 12, 5), time(8), time(9), now)
        validate_pickup_schedule(date(2026, 12, 5), time(9), time(11), now)
        validate_pickup_schedule(date(2026, 12, 6), time(12), time(14), now)
        with self.assertRaisesRegex(ValueError, "without an offset"):
            validate_pickup_schedule(date(2026, 12, 6), time(12, tzinfo=timezone.utc), time(14), now)

    def test_aware_timestamps_use_asia_kolkata_and_deadline_expiry(self):
        start, end = pickup_window_datetimes(date(2026, 12, 6), time(12), time(14))
        self.assertEqual(start.tzinfo, ZoneInfo("Asia/Kolkata"))
        self.assertEqual(start.utcoffset(), timedelta(hours=5, minutes=30))
        self.assertEqual(end.hour, 14)
        self.assertTrue(pickup_deadline_expired(date(2026, 12, 5), time(9), datetime(2026, 12, 5, 10, tzinfo=LOCAL_TZ)))
        self.assertFalse(pickup_deadline_expired(None, time(9), datetime(2026, 12, 5, 10, tzinfo=LOCAL_TZ)))

    def test_nullable_migration_preserves_existing_rows_without_date_backfill(self):
        migration_path = Path(__file__).resolve().parents[1] / "migrations" / "versions" / "20261205_0009_listing_pickup_date.py"
        spec = importlib.util.spec_from_file_location("pickup_date_migration", migration_path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.assertEqual(migration.down_revision, "20261204_0008")
        engine = create_engine("sqlite:///:memory:")
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE food_listings (id INTEGER PRIMARY KEY, food_name VARCHAR(100))"))
            connection.execute(text("INSERT INTO food_listings (id, food_name) VALUES (1, 'Legacy meal')"))
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration.upgrade()
            row = connection.execute(text("SELECT id, food_name, pickup_date FROM food_listings WHERE id = 1")).one()
            self.assertEqual((row.id, row.food_name, row.pickup_date), (1, "Legacy meal", None))
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
