"""Persistência e comparação de backups."""

from __future__ import annotations

import difflib
import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Backup, Device


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def latest_backup(db: Session, device_id: int) -> Backup | None:
    return db.execute(
        select(Backup)
        .where(Backup.device_id == device_id)
        .order_by(Backup.collected_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def store_backup(db: Session, device: Device, content: str) -> tuple[Backup | None, bool]:
    """Grava a config se ela mudou em relação à última coleta.

    Retorna (backup, changed). Se o conteúdo for idêntico ao último,
    não cria uma nova linha (dedupe) e retorna (último, False).
    """
    digest = sha256(content)
    last = latest_backup(db, device.id)

    if last is not None and last.sha256 == digest:
        return last, False

    backup = Backup(
        device_id=device.id,
        sha256=digest,
        size=len(content.encode("utf-8", "replace")),
        content=content,
    )
    db.add(backup)
    db.flush()
    return backup, True


def unified_diff(old: str, new: str, old_label: str = "anterior", new_label: str = "atual") -> str:
    """Diff unificado entre duas configurações."""
    diff = difflib.unified_diff(
        old.splitlines(),
        new.splitlines(),
        fromfile=old_label,
        tofile=new_label,
        lineterm="",
    )
    return "\n".join(diff)
