from fastapi import APIRouter, HTTPException, status

from rag.auth import authenticate_user, create_access_token, create_user
from rag.models import Token, UserCreate

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(req: UserCreate):
    create_user(req.username, req.password)
    return {"message": "User created"}


@router.post("/token", response_model=Token)
def login(req: UserCreate):
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )
    token = create_access_token(user)
    return Token(access_token=token)
