
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers.auth import router as auth_router
from app.database.connection import engine, Base
from app.models.user import User
from app.routers.users import router as users_router

app = FastAPI(
    title="Swiggy CampusSaver",
    description="Smart Food Rescue & Campus Feast Network",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)
app.include_router(auth_router)
app.include_router(users_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to Swiggy CampusSaver",
        "status": "Running"
    }


@app.get("/health")
def health():
    try:
        with engine.connect():
            return {
                "status": "Healthy",
                "database": "Connected"
            }
    except Exception as e:
        return {
            "status": "Unhealthy",
            "database": "Connection Failed",
            "error": str(e)
        }
