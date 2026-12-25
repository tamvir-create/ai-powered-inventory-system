from collections.abc import Callable
from typing import Any

import psycopg
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.security import decode_access_token
from app.database.connection import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def _unauthorized(detail: str = "Could not validate credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: psycopg.Connection = Depends(get_db),
) -> dict[str, Any]:
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise _unauthorized()

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise _unauthorized()

    user = db.execute(
        """
        SELECT user_id, full_name, username, email, role, is_active
        FROM app_users
        WHERE user_id = %s
        """,
        (user_id,),
    ).fetchone()

    if not user or not user["is_active"]:
        raise _unauthorized("User is inactive or does not exist")
    return user


def require_roles(*roles: str) -> Callable[..., dict[str, Any]]:
    def checker(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This action requires one of the roles: {', '.join(roles)}",
            )
        return user

    return checker
