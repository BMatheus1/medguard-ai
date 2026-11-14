import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import operator_keys
from app.db.session import get_db

bearer = HTTPBearer(auto_error=False)


def authenticate(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials:
        for key, owner in operator_keys().items():
            if secrets.compare_digest(key.encode(), credentials.credentials.encode()):
                return owner
    raise HTTPException(401, "Chave de acesso inválida.", headers={"WWW-Authenticate": "Bearer"})


class Pagination:
    def __init__(
        self,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ):
        self.offset = offset
        self.limit = limit


DB = Annotated[Session, Depends(get_db)]
Owner = Annotated[str, Depends(authenticate)]
Paging = Annotated[Pagination, Depends()]
