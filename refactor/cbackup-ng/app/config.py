"""Configuração da aplicação, carregada exclusivamente do ambiente.

Nenhum segredo tem valor padrão embutido: `secret_key` e `fernet_key` são
obrigatórios e a aplicação recusa iniciar sem eles. Isso corrige, por
construção, os achados da versão 1.x (cookieValidationKey fixa no código,
credenciais de banco versionadas).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CBACKUP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Segredos obrigatórios (sem default) ---
    #: chave para assinar o cookie de sessão (>= 32 bytes aleatórios).
    secret_key: str = Field(min_length=32)
    #: chave Fernet (base64, 32 bytes) para cifrar credenciais em repouso.
    fernet_key: str = Field(min_length=32)

    # --- Banco ---
    database_url: str = "sqlite:///./cbackup.db"

    # --- Sessão / login ---
    session_cookie: str = "cbackup_session"
    session_max_age: int = 60 * 60 * 8  # 8 horas
    #: tentativas de login por usuário antes do bloqueio temporário.
    login_max_attempts: int = 5
    login_lockout_seconds: int = 300

    # --- Coleta / agendador ---
    #: intervalo padrão (minutos) entre coletas automáticas dos devices.
    schedule_interval_minutes: int = 60
    #: se o agendador embutido deve iniciar junto com a aplicação web.
    scheduler_enabled: bool = True
    #: coletas simultâneas máximas.
    collect_max_workers: int = 8

    # --- Aplicação ---
    app_name: str = "cBackup NG"
    debug: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
