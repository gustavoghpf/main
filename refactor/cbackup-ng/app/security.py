"""Autenticação, hashing de senha e controle de acesso.

- Senhas de usuário com **Argon2id** (argon2-cffi), substituindo o esquema
  antigo e o limite arbitrário de 16 caracteres.
- Sessão por cookie assinado (Starlette SessionMiddleware).
- **Rate limiting** por usuário: após N falhas, bloqueio temporário.
- RBAC simples: papéis `admin` e `reader`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Role, User

_hasher = PasswordHasher()
settings = get_settings()


def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(hashed: str, plain: str) -> bool:
    try:
        return _hasher.verify(hashed, plain)
    except VerifyMismatchError:
        return False


def _now() -> datetime:
    return datetime.now(UTC)


def authenticate(db: Session, username: str, password: str) -> tuple[User | None, str | None]:
    """Valida usuário e senha respeitando o bloqueio por tentativas.

    Retorna (user, None) em sucesso ou (None, mensagem) em falha.
    """
    user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()

    # Resposta genérica para não revelar existência de usuário.
    generic = "Usuário ou senha inválidos."

    if user is None:
        return None, generic

    if not user.enabled:
        return None, "Acesso ao sistema negado."

    if user.locked_until and user.locked_until > _now():
        return None, "Conta temporariamente bloqueada por tentativas de login."

    if not verify_password(user.password_hash, password):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.login_max_attempts:
            user.locked_until = _now() + timedelta(seconds=settings.login_lockout_seconds)
            user.failed_attempts = 0
        db.commit()
        return None, generic

    # Sucesso: zera contadores.
    user.failed_attempts = 0
    user.locked_until = None
    db.commit()
    return user, None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Usuário logado, ou None. Use para páginas que podem ser públicas."""
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    user = db.get(User, user_id)
    if user is None or not user.enabled:
        return None
    return user


def require_user(user: User | None = Depends(get_current_user)) -> User:
    """Exige autenticação."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
        )
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    """Exige papel admin."""
    if user.role != Role.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permissão de administrador necessária.",
        )
    return user
