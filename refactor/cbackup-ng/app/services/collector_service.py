"""Ponte entre a interface/agendador, o motor de coleta e a persistência."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from ..collector.model import DeviceTarget, Job, Worker
from ..collector.ssh import collect
from ..models import Device, JobRun
from . import backup_service

log = logging.getLogger(__name__)


def _build_worker(device: Device) -> Worker:
    """Converte o worker/jobs do banco no modelo do motor de coleta."""
    jobs = [
        Job(
            name=j.name,
            command=j.command,
            sequence=j.sequence,
            timeout=j.timeout,
            capture=j.capture,
            ends_session=j.ends_session,
        )
        for j in device.worker.jobs
        if j.enabled
    ]
    return Worker(name=device.worker.name, jobs=jobs)


def _build_target(device: Device) -> DeviceTarget:
    """Monta o alvo com as credenciais decifradas (só em memória)."""
    cred = device.credential
    return DeviceTarget(
        host=device.ip,
        username=cred.ssh_login,
        password=cred.get_ssh_password() or "",
        port=cred.port,
        device_type=device.device_type,
    )


def collect_device(db: Session, device: Device) -> JobRun:
    """Executa a coleta de um device, persiste o resultado e registra o run."""
    run = JobRun(device_id=device.id, worker_id=device.worker_id)
    db.add(run)
    db.flush()

    result = collect(_build_target(device), _build_worker(device))

    run.finished_at = datetime.now(UTC)
    device.last_collected_at = run.finished_at

    if result.ok and result.config is not None:
        _, changed = backup_service.store_backup(db, device, result.config)
        run.ok = True
        run.changed = changed
        run.message = "Backup atualizado." if changed else "Sem alterações."
        device.last_status = "ok"
    else:
        run.ok = False
        run.message = result.error or "Falha desconhecida na coleta."
        device.last_status = "erro"
        log.warning("Coleta falhou para %s: %s", device.ip, run.message)

    db.commit()
    return run
