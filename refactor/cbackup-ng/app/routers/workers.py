"""Rotas de workers e jobs (sequências de coleta)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Job, User, Worker
from ..security import require_admin
from ..web import flash, render

router = APIRouter()


@router.get("/workers")
def list_workers(
    request: Request, db: Session = Depends(get_db), user: User = Depends(require_admin)
):
    workers = db.execute(select(Worker).order_by(Worker.name)).scalars().all()
    return render(request, "workers/list.html", user=user, workers=workers)


@router.post("/workers/new")
def create_worker(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    worker = Worker(name=name.strip(), description=description.strip() or None)
    db.add(worker)
    db.commit()
    flash(request, "Worker criado.", "success")
    return RedirectResponse(f"/workers/{worker.id}", status_code=303)


@router.get("/workers/{worker_id}")
def worker_detail(
    worker_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    worker = db.get(Worker, worker_id)
    if worker is None:
        flash(request, "Worker não encontrado.", "warning")
        return RedirectResponse("/workers", status_code=303)
    return render(request, "workers/detail.html", user=user, worker=worker)


@router.post("/workers/{worker_id}/jobs")
def add_job(
    worker_id: int,
    request: Request,
    name: str = Form(...),
    command: str = Form(...),
    timeout: int = Form(10),
    capture: bool = Form(False),
    ends_session: bool = Form(False),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    worker = db.get(Worker, worker_id)
    if worker is None:
        flash(request, "Worker não encontrado.", "warning")
        return RedirectResponse("/workers", status_code=303)

    next_seq = (
        db.execute(
            select(func.coalesce(func.max(Job.sequence), 0)).where(Job.worker_id == worker_id)
        ).scalar_one()
        + 1
    )
    db.add(
        Job(
            worker_id=worker_id,
            name=name.strip(),
            command=command,
            sequence=next_seq,
            timeout=timeout,
            capture=capture,
            ends_session=ends_session,
        )
    )
    db.commit()
    flash(request, "Job adicionado.", "success")
    return RedirectResponse(f"/workers/{worker_id}", status_code=303)


@router.post("/workers/{worker_id}/jobs/{job_id}/delete")
def delete_job(
    worker_id: int,
    job_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    job = db.get(Job, job_id)
    if job is not None and job.worker_id == worker_id:
        db.delete(job)
        db.commit()
        flash(request, "Job removido.", "success")
    return RedirectResponse(f"/workers/{worker_id}", status_code=303)
