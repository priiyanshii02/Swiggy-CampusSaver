
from enum import Enum


class UserRole(str, Enum):
    STUDENT = "student"
    RESTAURANT_PARTNER = "restaurant_partner"
    EVENT_ORGANIZER = "event_organizer"
    ADMIN = "admin"
