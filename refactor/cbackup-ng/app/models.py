"""Modelos de dados (SQLAlchemy 2.0)."""

from __future__ import annotations

import enum
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import crypto
from .db import Base


def _now() -> datetime:
    return datetime.now(UTC)


class Role(enum.StrEnum):
    admin = "admin"
    reader = "reader"


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.reader)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    @property
    def is_admin(self) -> bool:
        return self.role == Role.admin


class Credential(Base):
    """Perfil de acesso. As senhas ficam cifradas nas colunas `*_enc`."""

    __tablename__ = "credential"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    ssh_login: Mapped[str] = mapped_column(String(128))
    ssh_password_enc: Mapped[str | None] = mapped_column(Text)
    enable_password_enc: Mapped[str | None] = mapped_column(Text)
    port: Mapped[int] = mapped_column(Integer, default=22)

    devices: Mapped[list[Device]] = relationship(back_populates="credential")

    # --- Acesso ao segredo em texto puro (só em memória) ---
    def set_ssh_password(self, plain: str | None) -> None:
        self.ssh_password_enc = crypto.encrypt(plain)

    def get_ssh_password(self) -> str | None:
        return crypto.decrypt(self.ssh_password_enc)

    def set_enable_password(self, plain: str | None) -> None:
        self.enable_password_enc = crypto.encrypt(plain)

    def get_enable_password(self) -> str | None:
        return crypto.decrypt(self.enable_password_enc)


class Worker(Base):
    """Sequência de coleta (equivalente ao 'worker' da versão atual)."""

    __tablename__ = "worker"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    jobs: Mapped[list[Job]] = relationship(
        back_populates="worker",
        cascade="all, delete-orphan",
        order_by="Job.sequence",
    )
    devices: Mapped[list[Device]] = relationship(back_populates="worker")


class Job(Base):
    """Passo de um worker."""

    __tablename__ = "job"
    __table_args__ = (UniqueConstraint("worker_id", "sequence", name="uq_job_seq"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("worker.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(128))
    command: Mapped[str] = mapped_column(String(512))
    sequence: Mapped[int] = mapped_column(Integer)
    timeout: Mapped[int] = mapped_column(Integer, default=10)
    capture: Mapped[bool] = mapped_column(Boolean, default=False)
    ends_session: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    worker: Mapped[Worker] = relationship(back_populates="jobs")


class Device(Base):
    __tablename__ = "device"

    id: Mapped[int] = mapped_column(primary_key=True)
    hostname: Mapped[str] = mapped_column(String(128), index=True)
    ip: Mapped[str] = mapped_column(String(45), unique=True, index=True)
    vendor: Mapped[str] = mapped_column(String(64), default="huawei")
    model: Mapped[str | None] = mapped_column(String(64))
    device_type: Mapped[str] = mapped_column(String(64), default="huawei")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    credential_id: Mapped[int] = mapped_column(ForeignKey("credential.id"))
    worker_id: Mapped[int] = mapped_column(ForeignKey("worker.id"))

    last_status: Mapped[str | None] = mapped_column(String(32))
    last_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    credential: Mapped[Credential] = relationship(back_populates="devices")
    worker: Mapped[Worker] = relationship(back_populates="devices")
    backups: Mapped[list[Backup]] = relationship(
        back_populates="device",
        cascade="all, delete-orphan",
        order_by="Backup.collected_at.desc()",
    )


class Backup(Base):
    """Uma coleta de configuração. Versionamento por histórico + hash."""

    __tablename__ = "backup"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"))
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text)

    device: Mapped[Device] = relationship(back_populates="backups")


class JobRun(Base):
    """Histórico de execução de coleta (para auditoria e diagnóstico)."""

    __tablename__ = "job_run"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"))
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("worker.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ok: Mapped[bool] = mapped_column(Boolean, default=False)
    changed: Mapped[bool] = mapped_column(Boolean, default=False)
    message: Mapped[str | None] = mapped_column(String(512))
