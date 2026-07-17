from datetime import datetime, timedelta
import hmac
import time

import bcrypt
import mysql_queries
from config import config
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError, jwt

router = APIRouter()


def hash_password(password: str) -> str:
    """Return a bcrypt hash suitable for storage in the users table."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def is_bcrypt_hash(value: str) -> bool:
    return value.startswith(("$2a$", "$2b$", "$2y$"))


def authenticate_user(username: str) -> bool:
    result = mysql_queries.query(mysql_queries.connection, "SELECT 1 FROM users WHERE name = %s", (username,))
    return bool(result)


def authenticate_password(username: str, password: str) -> bool:
    """Verify bcrypt passwords and transparently upgrade legacy plaintext rows."""
    result = mysql_queries.query(mysql_queries.connection, "SELECT password FROM users WHERE name = %s", (username,))
    if not result:
        return False
    stored_password = result[0][0] or ""
    if is_bcrypt_hash(stored_password):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), stored_password.encode("utf-8"))
        except (ValueError, TypeError):
            return False
    if not hmac.compare_digest(stored_password, password):
        return False
    # Existing releases stored plaintext. Upgrade only after a valid login,
    # which avoids resetting a password that the server cannot know.
    mysql_queries.query(
        mysql_queries.connection,
        "UPDATE users SET password = %s WHERE name = %s",
        (hash_password(password), username),
    )
    return True


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    to_encode.update({"exp": datetime.utcnow() + (expires_delta or timedelta(minutes=15))})
    return jwt.encode(to_encode, config["auth_secret"], algorithm="HS256")


last_login_attempt: dict[str, float] = {}


@router.post("/login")
async def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends()):
    username = form_data.username.strip()
    now = time.time()
    if (last_attempt := last_login_attempt.get(username)) and now - last_attempt < 5:
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
    last_login_attempt[username] = now
    if not authenticate_user(username) or not authenticate_password(username, form_data.password):
        raise HTTPException(status_code=400, detail="用户名或密码错误")

    token = create_access_token({"sub": username}, timedelta(minutes=30))
    response = JSONResponse(content={"access_token": token, "token_type": "bearer", "username": username})
    origin = request.headers.get("origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    response.set_cookie(
        key="access_token", value=token, httponly=True, samesite="none", path="/",
        domain=config["domain"], secure=True, max_age=1800,
    )
    return response


@router.get("/check-login")
async def check_login(request: Request):
    token = request.cookies.get("access_token") or request.cookies.get("jwt")
    if not token:
        raise HTTPException(status_code=401, detail="未登录")
    try:
        username = jwt.decode(token, config["auth_secret"], algorithms=["HS256"]).get("sub")
        if not username or not authenticate_user(username):
            raise HTTPException(status_code=401, detail="无效凭证")
        return {"username": username, "status": "authenticated"}
    except JWTError:
        raise HTTPException(status_code=401, detail="无效凭证")


@router.get("/logout")
async def logout(request: Request):
    response = JSONResponse(content={"status": "logged out"})
    origin = request.headers.get("origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    for name in ("access_token", "jwt"):
        response.delete_cookie(key=name, path="/", domain=config["domain"], secure=True, samesite="none", httponly=True)
    return response
