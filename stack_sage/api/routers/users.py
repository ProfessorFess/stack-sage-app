from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from stack_sage.api.deps import CurrentUser, DB
from stack_sage.api.schemas.auth import RegisterRequest, UserResponse
from stack_sage.core.security import hash_password
from stack_sage.db.models import User, UserPreferences

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(body: RegisterRequest, db: DB) -> UserResponse:
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(email=body.email, hashed_password=hash_password(body.password))
    db.add(user)
    await db.flush()  # get user.id before creating preferences

    prefs = UserPreferences(user_id=user.id)
    db.add(prefs)

    return UserResponse(id=str(user.id), email=user.email, skill_level=user.skill_level.value)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: CurrentUser) -> UserResponse:
    return UserResponse(
        id=str(current_user.id),
        email=current_user.email,
        skill_level=current_user.skill_level.value,
    )
