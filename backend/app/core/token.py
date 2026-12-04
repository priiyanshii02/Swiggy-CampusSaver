
from datetime import datetime, timedelta, timezone
from jose import jwt

from app.core.config import SECRET_KEY

ALGORITHM = "HS256"


def create_access_token(data: dict, expires_delta=None):
    if not SECRET_KEY:
        raise RuntimeError("SECRET_KEY is not configured")

    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=30)

    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return encoded_jwt
