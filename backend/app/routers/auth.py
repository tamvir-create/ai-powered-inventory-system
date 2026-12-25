from typing import Any

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.deps import get_current_user, require_roles
from app.core.permissions import ADMIN
from app.core.security import create_access_token, hash_password, verify_password
from app.database.connection import get_db
from app.schemas.auth import TokenOut, UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/auth", tags=["1. Auth and Users"])

USER_COLS = "user_id, full_name, username, email, role, is_active"


def _fetch_user(db: psycopg.Connection, user_id: int) -> dict[str, Any] | None:
    return db.execute(f"SELECT {USER_COLS} FROM app_users WHERE user_id = %s", (user_id,)).fetchone()


@router.post("/login", response_model=TokenOut, summary="Login and get a JWT access token")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: psycopg.Connection = Depends(get_db),
):
    """Use username (or email) and password. Click Authorize in Swagger and enter these values."""
    user = db.execute(
        f"SELECT {USER_COLS}, password_hash FROM app_users WHERE username = %s OR email = %s",
        (form_data.username, form_data.username),
    ).fetchone()
    if not user or not verify_password(form_data.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is inactive. Contact the Admin.",
        )
    token, minutes = create_access_token(str(user["user_id"]), user["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in_minutes": minutes,
        "user": user,
    }


@router.get("/me", response_model=UserOut, summary="Current logged-in user")
def me(user: dict[str, Any] = Depends(get_current_user)):
    return user


@router.post("/logout", summary="Logout (stateless JWT)")
def logout(_user: dict[str, Any] = Depends(get_current_user)):
    """JWT tokens are stateless. The client must discard the token to log out."""
    return {"message": "Logged out. Discard the access token on the client."}


@router.post("/users", response_model=UserOut, status_code=201, summary="Create a user (Admin only)")
def create_user(
    payload: UserCreate,
    _admin: dict[str, Any] = Depends(require_roles(ADMIN)),
    db: psycopg.Connection = Depends(get_db),
):
    try:
        row = db.execute(
            f"""
            INSERT INTO app_users (full_name, username, email, password_hash, role)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING {USER_COLS}
            """,
            (
                payload.full_name,
                payload.username,
                payload.email,
                hash_password(payload.password),
                payload.role,
            ),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email already exists.",
        )
    return row


@router.get("/users", response_model=list[UserOut], summary="List users (Admin only)")
def list_users(
    _admin: dict[str, Any] = Depends(require_roles(ADMIN)),
    db: psycopg.Connection = Depends(get_db),
):
    return db.execute(f"SELECT {USER_COLS} FROM app_users ORDER BY user_id").fetchall()


@router.patch("/users/{user_id}", response_model=UserOut, summary="Update a user (Admin only)")
def update_user(
    user_id: int,
    payload: UserUpdate,
    admin: dict[str, Any] = Depends(require_roles(ADMIN)),
    db: psycopg.Connection = Depends(get_db),
):
    target = _fetch_user(db, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    data = payload.model_dump(exclude_unset=True)

    # The Admin cannot lock themselves out of the admin account.
    if user_id == admin["user_id"]:
        if data.get("is_active") is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own account.",
            )
        if data.get("role") is not None and data["role"] != ADMIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own Admin role.",
            )

    sets: list[str] = []
    params: list[Any] = []
    for field in ("full_name", "email", "role", "is_active"):
        if field in data and data[field] is not None:
            sets.append(f"{field} = %s")
            params.append(data[field])
    if data.get("password"):
        sets.append("password_hash = %s")
        params.append(hash_password(data["password"]))

    if not sets:
        return target

    params.append(user_id)
    try:
        row = db.execute(
            f"UPDATE app_users SET {', '.join(sets)} WHERE user_id = %s RETURNING {USER_COLS}",
            params,
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already exists.",
        )
    return row
