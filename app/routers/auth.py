from fastapi import APIRouter, HTTPException
from app.schemas.user import UserCreate, Token
from app.schemas.common import Message
from app.services.user_service import create_user, authenticate_user
from app.core.security import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/signup", response_model=Message, status_code=201)
def signup(payload: UserCreate):
    ok = create_user(payload.username, payload.password)
    if not ok:
        raise HTTPException(status_code=400, detail="Username already exists")
    return {"message": "User created successfully"}

@router.post("/login", response_model=Token)
def login(payload: UserCreate):
    if not authenticate_user(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(subject=payload.username)
    return {"token": token}