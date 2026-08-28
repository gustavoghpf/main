"""Rotas de visualização e comparação de backups."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Backup, Device, User
from ..security import require_user
from ..services.backup_service import unified_diff
from ..web import render

router = APIRouter()


@router.get("/backups/{backup_id}")
def view_backup(
    backup_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    backup = db.get(Backup, backup_id)
    if backup is None:
        return RedirectResponse("/devices", status_code=303)
    return render(request, "backups/view.html", user=user, backup=backup)


@router.get("/backups/{backup_id}/raw", response_class=PlainTextResponse)
def raw_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    backup = db.get(Backup, backup_id)
    if backup is None:
        return PlainTextResponse("not found", status_code=404)
    return PlainTextResponse(backup.content)


@router.get("/devices/{device_id}/diff")
def diff_backups(
    device_id: int,
    request: Request,
    a: int | None = None,
    b: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    device = db.get(Device, device_id)
    if device is None:
        return RedirectResponse("/devices", status_code=303)

    backups = device.backups  # ordenado desc por collected_at
    diff_text = ""
    old = new = None

    if a and b:
        old = db.get(Backup, a)
        new = db.get(Backup, b)
    elif len(backups) >= 2:
        new, old = backups[0], backups[1]

    if old is not None and new is not None:
        diff_text = unified_diff(
            old.content,
            new.content,
            old_label=str(old.collected_at),
            new_label=str(new.collected_at),
        )

    return render(
        request,
        "backups/diff.html",
        user=user,
        device=device,
        backups=backups,
        old=old,
        new=new,
        diff_text=diff_text,
    )
