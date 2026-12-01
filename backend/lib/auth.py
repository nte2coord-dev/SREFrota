import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, Request

COOKIE = "sre_admin"


def make_token() -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=12)
    return jwt.encode({"role": "admin", "exp": exp}, os.environ["JWT_SECRET"], algorithm="HS256")


def is_admin(request: Request) -> bool:
    token = request.cookies.get(COOKIE)
    if not token:
        return False
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"])
        return payload.get("role") == "admin"
    except jwt.PyJWTError:
        return False


async def require_admin(request: Request) -> None:
    if not is_admin(request):
        raise HTTPException(status_code=401, detail="Acesso restrito ao administrador")
