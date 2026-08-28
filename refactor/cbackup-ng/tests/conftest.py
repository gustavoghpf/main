"""Configuração dos testes: segredos e banco temporário antes de importar a app."""

from __future__ import annotations

import os
import tempfile

from cryptography.fernet import Fernet

os.environ.setdefault("CBACKUP_SECRET_KEY", "x" * 48)
os.environ.setdefault("CBACKUP_FERNET_KEY", Fernet.generate_key().decode())
os.environ.setdefault("CBACKUP_SCHEDULER_ENABLED", "false")
_dbfile = os.path.join(tempfile.gettempdir(), "cbackup_test.db")
os.environ.setdefault("CBACKUP_DATABASE_URL", f"sqlite:///{_dbfile}")
