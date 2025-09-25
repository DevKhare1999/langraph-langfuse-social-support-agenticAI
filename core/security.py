import datetime as dt
from typing import Optional
import jwt
from bcrypt import hashpw, gensalt, checkpw
from app.core.config import get_settings

def get_password_hash(password: str) -> str:
    return hashpw(password.encode("utf-8"), gensalt()).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))

def create_access_token(subject: str, expires_in_hours: int = 1) -> str:
    s = get_settings()
    payload = {
        "sub": subject,
        "exp": dt.datetime.utcnow() + dt.timedelta(hours=expires_in_hours),
        "iat": dt.datetime.utcnow(),
    }
    return jwt.encode(payload, s.SECRET_KEY, algorithm=s.JWT_ALGORITHM)

def decode_token(token: str) -> Optional[dict]:
    s = get_settings()
    try:
        return jwt.decode(token, s.SECRET_KEY, algorithms=[s.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None
