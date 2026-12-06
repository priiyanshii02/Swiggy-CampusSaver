
import logging

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.rate_limit import limiter
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.config import APP_NAME, CORS_ORIGINS
from app.database.connection import engine
from app.routers.auth import router as auth_router
from app.routers.events import router as events_router
from app.routers.orders import restaurant_router as restaurant_orders_router
from app.routers.orders import student_router as student_orders_router
from app.routers.quotations import router as quotations_router
from app.routers.admin import router as admin_router
from app.routers.demand import router as demand_router
from app.routers.surplus import router as surplus_router
from app.routers.pricing import router as pricing_router
from app.routers.recommendations import router as recommendations_router
from app.routers.event_matching import router as event_matching_router
from app.routers.waste_analytics import router as waste_analytics_router
from app.routers.admin_analytics import router as admin_analytics_router
from app.routers.reports import router as reports_router
from app.routers.restaurant_listings import router as restaurant_listings_router
from app.routers.restaurant_inventory import router as restaurant_inventory_router
from app.routers.restaurant_profile import router as restaurant_profile_router
from app.routers.student_bookings import router as student_bookings_router
from app.routers.student_discovery import router as student_discovery_router
from app.routers.users import router as users_router

logger = logging.getLogger(__name__)

app = FastAPI(
    title=APP_NAME,
    description="Smart Food Rescue & Campus Feast Network",
    version="1.0.0",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(events_router)
app.include_router(quotations_router)
app.include_router(users_router)
app.include_router(restaurant_listings_router)
app.include_router(restaurant_inventory_router)
app.include_router(restaurant_profile_router)
app.include_router(student_discovery_router)
app.include_router(student_bookings_router)
app.include_router(student_orders_router)
app.include_router(restaurant_orders_router)
app.include_router(admin_router)
app.include_router(reports_router)
app.include_router(demand_router)
app.include_router(surplus_router)
app.include_router(pricing_router)
app.include_router(recommendations_router)
app.include_router(event_matching_router)
app.include_router(waste_analytics_router)
app.include_router(admin_analytics_router)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    _: Request,
    exc: RequestValidationError,
):
    errors = [
        {
            "location": ".".join(str(part) for part in error["loc"][1:])
            if len(error["loc"]) > 1
            else ".".join(str(part) for part in error["loc"]),
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Validation failed",
            "errors": errors,
        },
    )


@app.exception_handler(IntegrityError)
async def handle_integrity_error(_, exc: IntegrityError):
    logger.warning("Database integrity constraint failed", exc_info=exc)
    return JSONResponse(
        status_code=409,
        content={"detail": "The request conflicts with existing data"},
    )


@app.exception_handler(SQLAlchemyError)
async def handle_database_error(_, exc: SQLAlchemyError):
    logger.exception("Database operation failed", exc_info=exc)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database operation failed"}
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_, exc: Exception):
    logger.exception("Unexpected application error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.get("/")
def home():
    return {
        "message": "Welcome to Swiggy CampusSaver",
        "status": "Running"
    }


@app.get("/health")
def health():
    return database_health()


@app.get("/api/health")
def api_health():
    return {
        "status": "healthy",
        "service": APP_NAME
    }


@app.get("/api/db-health")
def api_database_health():
    return database_health()


def database_health():
    if engine is None:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "unavailable",
                "detail": "Database is not configured"
            }
        )

    try:
        with engine.connect():
            return JSONResponse(
                status_code=200,
                content={
                    "status": "healthy",
                    "database": "connected"
                }
            )
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed", exc_info=exc)
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "disconnected",
                "detail": "Database connection is unavailable"
            }
        )
