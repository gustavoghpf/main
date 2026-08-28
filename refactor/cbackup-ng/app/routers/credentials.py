"""Rotas de credenciais. As senhas nunca são renderizadas de volta."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Credential, User
from ..security import require_admin
from ..web import flash, render

router = APIRouter()


@router.get("/credentials")
def list_credentials(
    request: Request, db: Session = Depends(get_db), user: User = Depends(require_admin)
):
    creds = db.execute(select(Credential).order_by(Credential.name)).scalars().all()
    return render(request, "credentials/list.html", user=user, credentials=creds)


@router.get("/credentials/new")
def new_credential(
    request: Request, db: Session = Depends(get_db), user: User = Depends(require_admin)
):
    return render(request, "credentials/form.html", user=user, credential=None)


@router.post("/credentials/new")
def create_credential(
    request: Request,
    name: str = Form(...),
    ssh_login: str = Form(...),
    ssh_password: str = Form(""),
    enable_password: str = Form(""),
    port: int = Form(22),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    cred = Credential(name=name.strip(), ssh_login=ssh_login.strip(), port=port)
    cred.set_ssh_password(ssh_password or None)
    cred.set_enable_password(enable_password or None)
    db.add(cred)
    db.commit()
    flash(request, "Credencial criada (senha cifrada em repouso).", "success")
    return RedirectResponse("/credentials", status_code=303)


@router.get("/credentials/{cred_id}/edit")
def edit_credential(
    cred_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    cred = db.get(Credential, cred_id)
    if cred is None:
        flash(request, "Credencial não encontrada.", "warning")
        return RedirectResponse("/credentials", status_code=303)
    return render(request, "credentials/form.html", user=user, credential=cred)


@router.post("/credentials/{cred_id}/edit")
def update_credential(
    cred_id: int,
    request: Request,
    name: str = Form(...),
    ssh_login: str = Form(...),
    ssh_password: str = Form(""),
    enable_password: str = Form(""),
    port: int = Form(22),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    cred = db.get(Credential, cred_id)
    if cred is None:
        flash(request, "Credencial não encontrada.", "warning")
        return RedirectResponse("/credentials", status_code=303)
    cred.name = name.strip()
    cred.ssh_login = ssh_login.strip()
    cred.port = port
    # Campos de senha em branco não alteram o valor já armazenado.
    if ssh_password:
        cred.set_ssh_password(ssh_password)
    if enable_password:
        cred.set_enable_password(enable_password)
    db.commit()
    flash(request, "Credencial atualizada.", "success")
    return RedirectResponse("/credentials", status_code=303)
