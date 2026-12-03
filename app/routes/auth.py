from fastapi import APIRouter, Response

from app.auth import CurrentUser, unauthorized
from app.config import ACCESS_TOKEN_SECONDS
from app.db.database import RequestSession
from app.repositories.user_repository import find_user_by_name
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/login", response_model=TokenResponse, responses={401: {"description": "Invalid credentials"}}
)
def login(credentials: LoginRequest, session: RequestSession, response: Response) -> TokenResponse:
    user = find_user_by_name(session, credentials.username)
    saved_hash = user.hashed_password if user is not None else None
    password_matches = verify_password(credentials.password.get_secret_value(), saved_hash)
    if not password_matches or user is None or not user.is_active:
        raise unauthorized()
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=create_access_token(user.id), expires_in=ACCESS_TOKEN_SECONDS)


@router.get("/me", response_model=UserResponse, responses={401: {"description": "Invalid token"}})
def profile(user: CurrentUser, response: Response) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return UserResponse.model_validate(user)
