"""Curated, privacy-conscious extraction from the application's SQLAlchemy models."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal, engine
from app.models import (
    Booking,
    CampusEvent,
    FoodListing,
    InventoryMovement,
    RestaurantProfile,
)


TABLE_COLUMNS = {
    "food_listings": ["listing_id", "restaurant_id", "food_name", "category", "available_quantity", "regular_price", "discounted_price", "pickup_start_time", "pickup_end_time", "location", "status", "created_at"],
    "bookings": ["booking_id", "listing_id", "quantity", "unit_price", "total_amount", "status", "booking_date"],
    "inventory_movements": ["movement_id", "listing_id", "booking_id", "movement_type", "quantity_change", "previous_quantity", "new_quantity", "created_at"],
    "restaurants": ["restaurant_id", "restaurant_name", "campus_location", "approval_status", "created_at"],
    "events": ["event_id", "event_date", "start_time", "end_time", "campus_location", "expected_attendees", "budget", "status", "created_at"],
}


def _records(session: Session, model: type, columns: dict[str, Any]) -> pd.DataFrame:
    rows = session.query(model).all()
    return pd.DataFrame([{key: getattr(row, attr) for key, attr in columns.items()} for row in rows])


def extract_ml_data(session: Session | None = None) -> dict[str, pd.DataFrame]:
    """Extract source tables using the shared SessionLocal configuration.

    Pass a session for isolated tests or an existing transaction. Only curated
    fields are returned; user identifiers, contacts, descriptions and free-form
    pickup instructions are excluded.
    """
    owns_session = session is None
    if session is None and engine is None:
        raise RuntimeError("Database is not configured; set DATABASE_URL first")
    db = session or SessionLocal()
    try:
        tables = {
            "food_listings": _records(db, FoodListing, {
                "listing_id": "id", "restaurant_id": "restaurant_id", "food_name": "food_name", "category": "category", "available_quantity": "available_quantity", "regular_price": "regular_price", "discounted_price": "discounted_price", "pickup_start_time": "pickup_start_time", "pickup_end_time": "pickup_end_time", "location": "location", "status": "status", "created_at": "created_at",
            }),
            "bookings": _records(db, Booking, {
                "booking_id": "id", "listing_id": "listing_id", "quantity": "quantity", "unit_price": "unit_price", "total_amount": "total_amount", "status": "status", "booking_date": "booking_date",
            }),
            "inventory_movements": _records(db, InventoryMovement, {
                "movement_id": "id", "listing_id": "listing_id", "booking_id": "booking_id", "movement_type": "movement_type", "quantity_change": "quantity_change", "previous_quantity": "previous_quantity", "new_quantity": "new_quantity", "created_at": "created_at",
            }),
            "restaurants": _records(db, RestaurantProfile, {
                "restaurant_id": "id", "restaurant_name": "restaurant_name", "campus_location": "campus_location", "approval_status": "approval_status", "created_at": "created_at",
            }),
            "events": _records(db, CampusEvent, {
                "event_id": "id", "event_date": "event_date", "start_time": "start_time", "end_time": "end_time", "campus_location": "campus_location", "expected_attendees": "expected_attendees", "budget": "budget", "status": "status", "created_at": "created_at",
            }),
        }
        return {name: frame.reindex(columns=TABLE_COLUMNS[name]) for name, frame in tables.items()}
    finally:
        if owns_session:
            db.close()
