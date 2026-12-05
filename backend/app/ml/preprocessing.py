"""Reusable cleaning and target construction for historical ML datasets."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from app.ml.data_loader import TABLE_COLUMNS

LOCAL_TZ = ZoneInfo("Asia/Kolkata")


def clean_frame(frame: pd.DataFrame | None, *, numeric: tuple[str, ...] = (), dates: tuple[str, ...] = (), categories: tuple[str, ...] = (), deduplicate: bool = True) -> pd.DataFrame:
    """Normalize nulls, decimals, timestamps and categories without mutating input."""
    data = pd.DataFrame() if frame is None else frame.copy()
    data = data.replace(r"^\s*$", pd.NA, regex=True)
    if deduplicate and not data.empty:
        data = data.drop_duplicates().reset_index(drop=True)
    for col in numeric:
        if col in data:
            def number(value: Any) -> float:
                if pd.isna(value):
                    return float("nan")
                try:
                    return float(Decimal(str(value)))
                except (InvalidOperation, ValueError, TypeError):
                    return float("nan")
            data[col] = data[col].map(number)
    for col in dates:
        if col in data:
            # Naive database values are interpreted as UTC; aware values retain
            # their instant and are converted only for local calendar features.
            data[col] = pd.to_datetime(data[col], errors="coerce", utc=True).dt.tz_convert(LOCAL_TZ)
    for col in ("event_date",):
        if col in data:
            data[col] = pd.to_datetime(data[col], errors="coerce").dt.date
    for col in ("pickup_start_time", "pickup_end_time", "start_time", "end_time"):
        if col in data:
            parsed = pd.to_datetime(data[col].astype("string"), errors="coerce", format="mixed")
            data[col] = parsed.dt.time
    for col in categories:
        if col in data:
            data[col] = data[col].map(lambda value: str(value).strip().casefold() if pd.notna(value) else pd.NA)
    return data


def preprocess_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    numeric = {
        "food_listings": ("listing_id", "restaurant_id", "available_quantity", "regular_price", "discounted_price"),
        "bookings": ("booking_id", "listing_id", "quantity", "unit_price", "total_amount"),
        "inventory_movements": ("movement_id", "listing_id", "booking_id", "quantity_change", "previous_quantity", "new_quantity"),
        "restaurants": ("restaurant_id",),
        "events": ("event_id", "expected_attendees", "budget"),
    }
    date_cols = {"food_listings": ("created_at",), "bookings": ("booking_date",), "inventory_movements": ("created_at",), "restaurants": ("created_at",), "events": ("created_at",)}
    cats = {"food_listings": ("food_name", "category", "location", "status"), "bookings": ("status",), "inventory_movements": ("movement_type",), "restaurants": ("restaurant_name", "campus_location", "approval_status"), "events": ("campus_location", "status")}
    cleaned = {}
    for name, cols in TABLE_COLUMNS.items():
        source = tables.get(name, pd.DataFrame(columns=cols)).reindex(columns=cols)
        cleaned[name] = clean_frame(source, numeric=numeric[name], dates=date_cols[name], categories=cats[name])
    # Database constraints reject these values, but legacy/imported rows must
    # not become model examples. Missing amounts remain missing, not zero.
    if not cleaned["food_listings"].empty:
        f = cleaned["food_listings"]
        valid = (f["available_quantity"] >= 0) & (f["regular_price"] >= 0) & (f["discounted_price"] >= 0) & (f["discounted_price"] <= f["regular_price"])
        cleaned["food_listings"] = f.loc[valid.fillna(False)].reset_index(drop=True)
    if not cleaned["bookings"].empty:
        b = cleaned["bookings"]
        cleaned["bookings"] = b.loc[((b.quantity > 0) & (b.unit_price.isna() | (b.unit_price >= 0)) & (b.total_amount >= 0)).fillna(False)].reset_index(drop=True)
    if not cleaned["inventory_movements"].empty:
        m = cleaned["inventory_movements"]
        cleaned["inventory_movements"] = m.loc[((m.previous_quantity >= 0) & (m.new_quantity >= 0) & (m.quantity_change == m.new_quantity - m.previous_quantity)).fillna(False)].reset_index(drop=True)
    return cleaned
