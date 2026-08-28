"""Utilitários de renderização: templates Jinja2, flash e contexto comum."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from .config import get_settings
from .security import get_current_user

_templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
settings = get_settings()


def flash(request: Request, message: str, category: str = "info") -> None:
    """Empilha uma mensagem para ser exibida na próxima renderização."""
    request.session.setdefault("_flashes", []).append({"m": message, "c": category})


def _pop_flashes(request: Request) -> list[dict[str, str]]:
    return request.session.pop("_flashes", [])


def render(request: Request, template: str, **context: Any) -> HTMLResponse:
    """Renderiza um template injetando usuário, flashes e config."""
    db = context.pop("db", None)
    user = context.pop("user", None)
    if user is None and db is not None:
        user = get_current_user(request, db)
    ctx = {
        "current_user": user,
        "app_name": settings.app_name,
        "flashes": _pop_flashes(request),
        **context,
    }
    return _templates.TemplateResponse(request, template, ctx)
