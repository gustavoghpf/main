"""Rotas de equipamentos (devices) e disparo de coleta."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Credential, Device, User, Worker
from ..scheduler import collect_one
from ..security import require_admin, require_user
from ..web import flash, render

router = APIRouter()


@router.get("/")
def index():
    return RedirectResponse("/devices", status_code=307)


@router.get("/devices")
def list_devices(
    request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)
):
    devices = db.execute(select(Device).order_by(Device.hostname)).scalars().all()
    return render(request, "devices/list.html", user=user, devices=devices)


@router.get("/devices/new")
def new_device(
    request: Request, db: Session = Depends(get_db), user: User = Depends(require_admin)
):
    return render(
        request,
        "devices/form.html",
        user=user,
        device=None,
        credentials=db.execute(select(Credential).order_by(Credential.name)).scalars().all(),
        workers=db.execute(select(Worker).order_by(Worker.name)).scalars().all(),
    )


@router.post("/devices/new")
def create_device(
    request: Request,
    hostname: str = Form(...),
    ip: str = Form(...),
    model: str = Form(""),
    device_type: str = Form("huawei"),
    credential_id: int = Form(...),
    worker_id: int = Form(...),
    enabled: bool = Form(False),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    device = Device(
        hostname=hostname.strip(),
        ip=ip.strip(),
        model=model.strip() or None,
        device_type=device_type.strip() or "huawei",
        vendor="huawei",
        credential_id=credential_id,
        worker_id=worker_id,
        enabled=enabled,
    )
    db.add(device)
    db.commit()
    flash(request, "Equipamento criado.", "success")
    return RedirectResponse("/devices", status_code=303)


@router.get("/devices/{device_id}")
def device_detail(
    device_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    device = db.get(Device, device_id)
    if device is None:
        flash(request, "Equipamento não encontrado.", "warning")
        return RedirectResponse("/devices", status_code=303)
    return render(request, "devices/detail.html", user=user, device=device)


@router.post("/devices/{device_id}/collect")
def collect_now(
    device_id: int,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    device = db.get(Device, device_id)
    if device is None:
        flash(request, "Equipamento não encontrado.", "warning")
        return RedirectResponse("/devices", status_code=303)
    # Executa em background para não bloquear a requisição (Netmiko é lento).
    background.add_task(collect_one, device_id)
    flash(request, f"Coleta de {device.hostname} iniciada.", "info")
    return RedirectResponse(f"/devices/{device_id}", status_code=303)


@router.post("/devices/{device_id}/toggle")
def toggle_device(
    device_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    device = db.get(Device, device_id)
    if device is not None:
        device.enabled = not device.enabled
        db.commit()
        flash(request, "Estado do equipamento atualizado.", "success")
    return RedirectResponse("/devices", status_code=303)
