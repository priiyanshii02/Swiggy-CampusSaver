"""Seed a clearly labeled, local-only CampusSaver walkthrough dataset."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.demo_support import BACKEND_ROOT, DEMO_ACCOUNTS, DEMO_DATABASE_NAME, RESTAURANT_DATA, create_local_demo_database, load_demo_environment


def seed() -> dict:
    url = load_demo_environment(require_accounts=True)
    created_database = create_local_demo_database(url)
    env = os.environ.copy()
    migration = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_ROOT, env=env, capture_output=True, text=True)
    if migration.returncode:
        raise RuntimeError("Alembic could not initialize the isolated demo database: " + migration.stderr[-1200:])

    from app.core.security import hash_password
    from app.database.connection import SessionLocal
    from app.models.booking import Booking
    from app.models.event import CampusEvent
    from app.models.event_order import EventOrder
    from app.models.inventory_movement import InventoryMovement
    from app.models.listing import FoodListing
    from app.models.quotation import RestaurantQuotation
    from app.models.quotation_request import QuotationRequest
    from app.models.restaurant import RestaurantProfile
    from app.models.user import User
    from app.services.pickup_schedule import campus_now

    db = SessionLocal()
    added = {"users": 0, "restaurants": 0, "listings": 0, "bookings": 0, "events": 0, "quotes": 0, "event_orders": 0}
    try:
        accounts = {}
        env_values = __import__("dotenv").dotenv_values(BACKEND_ROOT / ".env.demo")
        for key, spec in DEMO_ACCOUNTS.items():
            user = db.query(User).filter(User.email == spec["email"]).first()
            if user is None:
                user = User(full_name=spec["name"], email=spec["email"], role=spec["role"],
                            hashed_password=hash_password(str(env_values[spec["password_env"]])), is_active=True)
                db.add(user); db.flush(); added["users"] += 1
            elif user.role != spec["role"] or not user.full_name.startswith("[DEMO]"):
                raise RuntimeError(f"Demo email collision has incompatible account metadata: {spec['email']}")
            accounts[key] = user
        db.flush()

        restaurants = {}
        for key, data in RESTAURANT_DATA.items():
            restaurant = db.query(RestaurantProfile).filter(RestaurantProfile.owner_user_id == accounts[key].id).first()
            if restaurant is None:
                restaurant = RestaurantProfile(owner_user_id=accounts[key].id, restaurant_name=data["name"],
                    description=data["description"], address=data["address"], campus_location=data["campus_location"],
                    contact_information="[DEMO] Local walkthrough only", approval_status="approved")
                db.add(restaurant); db.flush(); added["restaurants"] += 1
            restaurants[key] = restaurant

        today = date.today()
        listing_specs = [
            ("[DEMO] Paneer Rice Bowl", "meals", 20, "150.00", "80.00", "restaurant_north", "North Campus"),
            ("[DEMO] Vegetable Biryani Box", "meals", 18, "140.00", "75.00", "restaurant_north", "North Campus"),
            ("[DEMO] Chickpea Salad", "meals", 12, "120.00", "65.00", "restaurant_north", "North Campus"),
            ("[DEMO] Masala Dosa Pair", "meals", 16, "110.00", "60.00", "restaurant_east", "East Campus"),
            ("[DEMO] Idli Snack Pack", "snacks", 14, "80.00", "45.00", "restaurant_east", "East Campus"),
            ("[DEMO] Veg Puff Duo", "snacks", 22, "70.00", "35.00", "restaurant_central", "Central Campus"),
            ("[DEMO] Banana Muffin", "bakery", 15, "90.00", "45.00", "restaurant_central", "Central Campus"),
            ("[DEMO] Lemon Cooler", "beverages", 25, "60.00", "30.00", "restaurant_central", "Central Campus"),
            ("[DEMO] Fruit Cup", "produce", 10, "100.00", "55.00", "restaurant_east", "East Campus"),
            ("[DEMO] Curd Rice", "meals", 13, "100.00", "55.00", "restaurant_north", "North Campus"),
            ("[DEMO] Veg Sandwich", "meals", 19, "125.00", "68.00", "restaurant_central", "Central Campus"),
            ("[DEMO] Coconut Chutney Idli", "meals", 11, "95.00", "50.00", "restaurant_east", "East Campus"),
            ("[DEMO] Brownie Slice", "desserts", 9, "85.00", "42.00", "restaurant_central", "Central Campus"),
            ("[DEMO] Seasonal Fruit Bowl", "produce", 8, "115.00", "62.00", "restaurant_north", "North Campus"),
            ("[DEMO] Filter Coffee", "beverages", 21, "55.00", "28.00", "restaurant_east", "East Campus"),
            ("[DEMO] Low Stock Pickup Soon", "meals", 4, "160.00", "90.00", "restaurant_north", "North Campus"),
            ("[DEMO] Pickup in Three Hours", "meals", 16, "135.00", "72.00", "restaurant_central", "Central Campus"),
            ("[DEMO] Pickup in Five Hours", "snacks", 24, "75.00", "40.00", "restaurant_east", "East Campus"),
        ]
        listings = {}
        for index, spec in enumerate(listing_specs):
            name, category, quantity, regular, discounted, restaurant_key, location = spec
            listing = db.query(FoodListing).filter(FoodListing.food_name == name).first()
            if listing is None:
                listing = FoodListing(restaurant_id=restaurants[restaurant_key].id, food_name=name,
                    description="[DEMO] Seeded local presentation listing; not a real offer.", category=category,
                    available_quantity=quantity, regular_price=Decimal(regular), discounted_price=Decimal(discounted),
                    pickup_date=today + timedelta(days=1 if index < 15 else 0), pickup_start_time=time(12, 0),
                    pickup_end_time=time(18, 0), location=location, food_safety_information="[DEMO] Example handling note.", status="published")
                db.add(listing); db.flush()
                db.add(InventoryMovement(listing_id=listing.id, movement_type="initial_stock", previous_quantity=0,
                    new_quantity=quantity, quantity_change=quantity, reason="[DEMO] Documented initial listed supply"))
                added["listings"] += 1
            listings[name] = listing

        local_now = campus_now()
        for minutes in (30, 90, 180, 300):
            name = f"[DEMO] Pricing boundary {minutes} minutes"
            listing = db.query(FoodListing).filter(FoodListing.food_name == name).first()
            if listing is None:
                end_at = local_now + timedelta(minutes=minutes)
                start_at = end_at - timedelta(hours=1)
                quantity = 4 if minutes == 30 else 12
                listing = FoodListing(restaurant_id=restaurants["restaurant_north"].id, food_name=name,
                    description="[DEMO] Local time-boundary pricing scenario.", category="meals",
                    available_quantity=quantity, regular_price=Decimal("150.00"), discounted_price=Decimal("80.00"),
                    pickup_date=end_at.date(), pickup_start_time=start_at.time().replace(microsecond=0),
                    pickup_end_time=end_at.time().replace(microsecond=0), location="North Campus",
                    food_safety_information="[DEMO] Example handling note.", status="published")
                if listing.pickup_start_time >= listing.pickup_end_time:
                    # The listing schema requires same-day pickup windows.
                    listing.pickup_start_time = time(0, 1)
                db.add(listing); db.flush()
                db.add(InventoryMovement(listing_id=listing.id, movement_type="initial_stock", previous_quantity=0,
                    new_quantity=quantity, quantity_change=quantity, reason="[DEMO] Documented initial listed supply"))
                added["listings"] += 1
            listings[name] = listing

        # Explicit QA-only legacy rows show unavailable states; they are
        # intentionally not exposed as bookable recommendations.
        for name, pickup_date in (("[DEMO QA] Expired pickup listing", today - timedelta(days=1)),
                                  ("[DEMO QA] Legacy listing without pickup date", None)):
            listing = db.query(FoodListing).filter(FoodListing.food_name == name).first()
            if listing is None:
                quantity = 6
                listing = FoodListing(restaurant_id=restaurants["restaurant_north"].id, food_name=name,
                    description="[DEMO QA] Legacy eligibility state; not a real offer.", category="other",
                    available_quantity=quantity, regular_price=Decimal("100.00"), discounted_price=Decimal("50.00"),
                    pickup_date=pickup_date, pickup_start_time=time(12), pickup_end_time=time(18),
                    location="North Campus", food_safety_information=None, status="published")
                db.add(listing); db.flush()
                db.add(InventoryMovement(listing_id=listing.id, movement_type="initial_stock", previous_quantity=0,
                    new_quantity=quantity, quantity_change=quantity, reason="[DEMO QA] Legacy initial listed supply"))
                added["listings"] += 1

        history = [
            ("student_personalized", "[DEMO] Paneer Rice Bowl", 5, "completed", Decimal("80.00")),
            ("student_personalized", "[DEMO] Vegetable Biryani Box", 2, "completed", Decimal("75.00")),
            ("student_personalized", "[DEMO] Banana Muffin", 1, "completed", Decimal("45.00")),
            ("student_cold", "[DEMO] Veg Puff Duo", 1, "cancelled", Decimal("35.00")),
            ("student_cold", "[DEMO] Idli Snack Pack", 1, "pending", Decimal("45.00")),
            ("student_cold", "[DEMO] Paneer Rice Bowl", 3, "pending", Decimal("80.00")),
        ]
        for student_key, name, quantity, state, price in history:
            marker = f"[DEMO] walk-through {student_key} {name} {state}"
            booking = db.query(Booking).filter(Booking.pickup_information == marker).first()
            if booking is not None:
                continue
            listing = listings[name]
            previous = listing.available_quantity
            if previous < quantity:
                raise RuntimeError("Insufficient demo inventory for idempotent booking seed")
            listing.available_quantity -= quantity
            booking = Booking(student_id=accounts[student_key].id, listing_id=listing.id, quantity=quantity,
                unit_price=price, total_amount=price * quantity, status=state, pickup_information=marker)
            db.add(booking); db.flush()
            db.add(InventoryMovement(listing_id=listing.id, booking_id=booking.id, movement_type="booking_reserved",
                previous_quantity=previous, new_quantity=listing.available_quantity, quantity_change=-quantity,
                reason="[DEMO] Walk-through student reservation"))
            if state == "cancelled":
                reserved_quantity = listing.available_quantity
                listing.available_quantity += quantity
                db.add(InventoryMovement(listing_id=listing.id, booking_id=booking.id, movement_type="booking_cancelled",
                    previous_quantity=reserved_quantity, new_quantity=listing.available_quantity, quantity_change=quantity,
                    reason="[DEMO] Cancelled walk-through reservation restored to stock"))
            added["bookings"] += 1

        event = db.query(CampusEvent).filter(CampusEvent.event_name == "[DEMO] Campus Welcome Lunch").first()
        if event is None:
            event = CampusEvent(organizer_id=accounts["organizer"].id, event_name="[DEMO] Campus Welcome Lunch",
                description="[DEMO] Local event matching walkthrough.", event_date=today + timedelta(days=7),
                start_time=time(12), end_time=time(14), venue="[DEMO] Commons", campus_location="North Campus",
                expected_attendees=40, food_requirements="Vegetarian rice bowls and snacks",
                dietary_preferences="Vegetarian", special_instructions="[DEMO] Scenario data",
                budget=Decimal("10000.00"), status="open")
            db.add(event); db.flush(); added["events"] += 1
        request = db.query(QuotationRequest).filter(QuotationRequest.event_id == event.id,
            QuotationRequest.restaurant_id == restaurants["restaurant_north"].id).first()
        if request is None:
            request = QuotationRequest(event_id=event.id, organizer_id=accounts["organizer"].id,
                restaurant_id=restaurants["restaurant_north"].id, food_requirements=event.food_requirements,
                required_quantities={"rice bowls": 40}, number_of_attendees=40, dietary_preferences="Vegetarian",
                fulfillment_type="delivery", fulfillment_details="[DEMO] Commons", event_date=event.event_date,
                start_time=event.start_time, end_time=event.end_time, venue=event.venue,
                campus_location=event.campus_location, budget=event.budget, status="submitted")
            db.add(request); db.flush()
        quotation = db.query(RestaurantQuotation).filter(RestaurantQuotation.request_id == request.id).first()
        if quotation is None:
            quotation = RestaurantQuotation(request_id=request.id, event_id=event.id,
                restaurant_id=restaurants["restaurant_north"].id, quoted_amount=Decimal("8000.00"),
                food_details="[DEMO] Vegetarian rice bowls for 40", menu_description="[DEMO] Example menu",
                quantity_offered=40, pricing_unit="per_person", price_per_unit=Decimal("200.00"),
                additional_charges=Decimal("0.00"), preparation_delivery_details="[DEMO] Example delivery",
                terms_and_conditions="[DEMO] Demonstration quote only", valid_until=datetime.now(timezone.utc)+timedelta(days=3), status="submitted")
            db.add(quotation); db.flush(); added["quotes"] += 1
            request.status = "submitted"
        if not db.query(EventOrder).filter(EventOrder.event_id == event.id).first():
            db.add(EventOrder(event_id=event.id, request_id=request.id, accepted_quotation_id=quotation.id,
                restaurant_id=quotation.restaurant_id, total_amount=quotation.quoted_amount, status="confirmed"))
            event.status = "confirmed"; added["event_orders"] += 1

        match_event = db.query(CampusEvent).filter(CampusEvent.event_name == "[DEMO] Vegetarian Student Society Mixer").first()
        if match_event is None:
            match_event = CampusEvent(organizer_id=accounts["organizer"].id,
                event_name="[DEMO] Vegetarian Student Society Mixer",
                description="[DEMO] Open event for restaurant matching walkthrough.",
                event_date=today + timedelta(days=10), start_time=time(17), end_time=time(19),
                venue="[DEMO] East Hall", campus_location="East Campus", expected_attendees=24,
                food_requirements="Vegetarian snacks and South Indian meals",
                dietary_preferences="Vegetarian", special_instructions="[DEMO] Matching scenario",
                budget=Decimal("6000.00"), status="open")
            db.add(match_event); db.flush(); added["events"] += 1
        match_request = db.query(QuotationRequest).filter(QuotationRequest.event_id == match_event.id,
            QuotationRequest.restaurant_id == restaurants["restaurant_east"].id).first()
        if match_request is None:
            match_request = QuotationRequest(event_id=match_event.id, organizer_id=accounts["organizer"].id,
                restaurant_id=restaurants["restaurant_east"].id, food_requirements=match_event.food_requirements,
                required_quantities={"snack packs": 24}, number_of_attendees=24,
                dietary_preferences="Vegetarian", fulfillment_type="pickup",
                fulfillment_details="[DEMO] East Hall pickup counter", event_date=match_event.event_date,
                start_time=match_event.start_time, end_time=match_event.end_time, venue=match_event.venue,
                campus_location=match_event.campus_location, budget=match_event.budget, status="submitted")
            db.add(match_request); db.flush()
        match_quote = db.query(RestaurantQuotation).filter(RestaurantQuotation.request_id == match_request.id).first()
        if match_quote is None:
            match_quote = RestaurantQuotation(request_id=match_request.id, event_id=match_event.id,
                restaurant_id=restaurants["restaurant_east"].id, quoted_amount=Decimal("4800.00"),
                food_details="[DEMO] Snack packs for 24 attendees", menu_description="[DEMO] Example menu",
                quantity_offered=24, pricing_unit="per_person", price_per_unit=Decimal("200.00"),
                additional_charges=Decimal("0.00"), preparation_delivery_details="[DEMO] Pickup at East Hall",
                terms_and_conditions="[DEMO] Demonstration quote only",
                valid_until=datetime.now(timezone.utc)+timedelta(days=3), status="submitted")
            db.add(match_quote); match_request.status = "submitted"; added["quotes"] += 1

        db.commit()
        return {"status": "seeded", "database": DEMO_DATABASE_NAME, "database_created": created_database,
            "accounts": {key: {"id": value.id, "email": value.email, "role": value.role} for key, value in accounts.items()},
            "restaurants": {key: value.id for key, value in restaurants.items()},
            "added_records": added,
            "record_totals": {"users": db.query(User).count(), "restaurants": db.query(RestaurantProfile).count(),
                "listings": db.query(FoodListing).count(), "bookings": db.query(Booking).count(),
                "events": db.query(CampusEvent).count(), "quotations": db.query(RestaurantQuotation).count(),
                "event_orders": db.query(EventOrder).count()}}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-local-demo", action="store_true")
    args = parser.parse_args()
    if not args.allow_local_demo:
        parser.error("refusing to seed without --allow-local-demo")
    try:
        print(json.dumps(seed(), indent=2))
    except Exception as exc:
        print(json.dumps({"status": "failed", "detail": str(exc)}, indent=2), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
