"""Leakage-aware supervised dataset builders; no models are trained here."""

from __future__ import annotations

import pandas as pd

from app.ml.preprocessing import LOCAL_TZ, preprocess_tables

# Whitelists are the only columns safe to use as model inputs from this schema.
# Mutable listing/restaurant fields are not historically versioned, so they are
# excluded from these inputs even though discount metadata is calculated below.
DEMAND_FEATURES = ["listing_id", "day_of_week", "month", "is_weekend"]
SURPLUS_FEATURES = ["listing_id", "day_of_week", "month", "is_weekend"]


def add_calendar_features(frame: pd.DataFrame, timestamp_col: str) -> pd.DataFrame:
    out = frame.copy()
    if timestamp_col not in out:
        return out
    ts = pd.to_datetime(out[timestamp_col], errors="coerce", utc=True).dt.tz_convert(LOCAL_TZ)
    out["day_of_week"] = ts.dt.dayofweek
    out["month"] = ts.dt.month
    out["booking_hour"] = ts.dt.hour
    out["is_weekend"] = ts.dt.dayofweek.isin([5, 6]).astype("Int64")
    out["local_date"] = ts.dt.date
    return out


def prepare_demand_dataset(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per listing and local booking date with observed booking-intent quantity.

    All booking quantities count toward the target, including subsequently
    cancelled and no-show bookings: these statuses describe post-booking
    outcomes and are deliberately not features. This measures observed
    reservations, not unconstrained demand (stockouts suppress unrecorded demand).
    Days without a booking are absent because exposure/stockout history is not
    sufficient to assert that zero bookings means zero demand.
    """
    data = preprocess_tables(tables)
    bookings = data["bookings"]
    if bookings.empty:
        return pd.DataFrame(columns=["listing_id", "local_date", "day_of_week", "month", "booking_hour", "is_weekend", "daily_booked_quantity"])
    timed = add_calendar_features(bookings, "booking_date").dropna(subset=["local_date", "listing_id", "quantity"])
    daily = timed.groupby(["listing_id", "local_date"], as_index=False).agg(
        daily_booked_quantity=("quantity", "sum"),
        booking_hour=("booking_hour", "median"),
        day_of_week=("day_of_week", "first"),
        month=("month", "first"),
        is_weekend=("is_weekend", "first"),
    )
    listings = data["food_listings"][["listing_id", "category", "restaurant_id"]].drop_duplicates("listing_id")
    restaurants = data["restaurants"][["restaurant_id", "campus_location"]].drop_duplicates("restaurant_id")
    daily = daily.merge(listings, on="listing_id", how="left").merge(restaurants, on="restaurant_id", how="left")
    return daily[["listing_id", "restaurant_id", "local_date", "day_of_week", "month", "booking_hour", "is_weekend", "daily_booked_quantity"]]


def prepare_surplus_dataset(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per historical opening-stock movement; target is its new_quantity.

    `available_quantity` and all booking/movement outcomes after opening stock
    are excluded. The opening movement's quantity is used as target, never the
    listing's current stock value.
    """
    data = preprocess_tables(tables)
    movements = data["inventory_movements"]
    if movements.empty:
        return pd.DataFrame(columns=[*SURPLUS_FEATURES, "initial_surplus_quantity", "local_date"])
    initial = movements.loc[movements["movement_type"] == "initial_stock"].copy()
    if initial.empty:
        return pd.DataFrame(columns=[*SURPLUS_FEATURES, "initial_surplus_quantity", "local_date"])
    initial = add_calendar_features(initial, "created_at")
    initial["initial_surplus_quantity"] = initial["new_quantity"]
    listings = data["food_listings"][["listing_id", "restaurant_id", "category", "regular_price", "discounted_price"]].drop_duplicates("listing_id")
    restaurants = data["restaurants"][["restaurant_id", "campus_location"]].drop_duplicates("restaurant_id")
    result = initial.merge(listings, on="listing_id", how="left").merge(restaurants, on="restaurant_id", how="left")
    result["discount_percentage"] = ((result.regular_price - result.discounted_price) / result.regular_price.replace({0: pd.NA}) * 100).where(result.regular_price > 0)
    return result[["listing_id", "day_of_week", "month", "is_weekend", "regular_price", "discounted_price", "discount_percentage", "initial_surplus_quantity", "local_date"]]
