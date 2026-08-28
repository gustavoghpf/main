"""Agendamento e execução das coletas.

Usa APScheduler para disparar coletas periódicas dos devices habilitados. Como
o Netmiko é bloqueante, as coletas rodam num pool de threads limitado
(`collect_max_workers`).
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from .config import get_settings
from .db import SessionLocal
from .models import Device
from .services.collector_service import collect_device

log = logging.getLogger(__name__)
settings = get_settings()

scheduler = BackgroundScheduler(timezone="UTC")


def collect_one(device_id: int) -> None:
    """Coleta um único device numa sessão própria. Seguro para thread."""
    db = SessionLocal()
    try:
        device = db.get(Device, device_id)
        if device is None or not device.enabled:
            return
        collect_device(db, device)
    except Exception:  # noqa: BLE001 - fronteira de thread: nunca derruba o pool
        log.exception("Erro coletando device %s", device_id)
    finally:
        db.close()


def collect_all() -> None:
    """Coleta todos os devices habilitados, em paralelo limitado."""
    db = SessionLocal()
    try:
        ids = list(
            db.execute(select(Device.id).where(Device.enabled.is_(True))).scalars()
        )
    finally:
        db.close()

    if not ids:
        return

    log.info("Coleta agendada: %d devices", len(ids))
    with ThreadPoolExecutor(max_workers=settings.collect_max_workers) as pool:
        pool.map(collect_one, ids)


def start_scheduler() -> None:
    if not settings.scheduler_enabled:
        log.info("Agendador desabilitado por configuração.")
        return
    scheduler.add_job(
        collect_all,
        trigger="interval",
        minutes=settings.schedule_interval_minutes,
        id="collect_all",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()
    log.info(
        "Agendador iniciado (intervalo=%d min).", settings.schedule_interval_minutes
    )


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
