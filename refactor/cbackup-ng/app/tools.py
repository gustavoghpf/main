"""Utilitários de linha de comando.

Uso:
    python -m app.tools genkey                 # gera SECRET_KEY e FERNET_KEY
    python -m app.tools init-db                # cria as tabelas
    python -m app.tools create-user USER ROLE  # cria/atualiza usuário (senha via prompt/env)
    python -m app.tools seed-huawei            # cria o worker de backup Huawei
"""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys

# Imports pesados (db/models/security) são feitos dentro de cada comando, para
# que `genkey` funcione antes de existir um .env com as chaves obrigatórias.


def cmd_genkey() -> None:
    from .crypto import generate_key

    print(f"CBACKUP_SECRET_KEY={secrets.token_urlsafe(48)}")
    print(f"CBACKUP_FERNET_KEY={generate_key()}")


def cmd_init_db() -> None:
    from .db import init_db

    init_db()
    print("Tabelas criadas/atualizadas.")


def cmd_create_user(username: str, role: str) -> None:
    from sqlalchemy import select

    from .db import SessionLocal, init_db
    from .models import Role, User
    from .security import hash_password

    if role not in (r.value for r in Role):
        sys.exit(f"Papel inválido: {role}. Use 'admin' ou 'reader'.")
    # Senha via env (não-interativo) ou prompt.
    password = os.environ.get("CBACKUP_NEW_USER_PASSWORD") or getpass.getpass("Senha: ")
    if len(password) < 8:
        sys.exit("A senha deve ter ao menos 8 caracteres.")

    init_db()
    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if user is None:
            user = User(username=username, password_hash=hash_password(password), role=Role(role))
            db.add(user)
            action = "criado"
        else:
            user.password_hash = hash_password(password)
            user.role = Role(role)
            user.enabled = True
            user.locked_until = None
            user.failed_attempts = 0
            action = "atualizado"
        db.commit()
        print(f"Usuário '{username}' ({role}) {action}.")
    finally:
        db.close()


def cmd_seed_huawei() -> None:
    """Cria o worker equivalente ao 'Huawei-Backup-Worker' atual."""
    from sqlalchemy import select

    from .db import SessionLocal, init_db
    from .models import Job, Worker

    init_db()
    db = SessionLocal()
    try:
        exists = db.execute(
            select(Worker).where(Worker.name == "huawei_backup_ssh")
        ).scalar_one_or_none()
        if exists:
            print("Worker 'huawei_backup_ssh' já existe.")
            return
        worker = Worker(name="huawei_backup_ssh", description="Backup SSH de equipamentos Huawei")
        worker.jobs = [
            Job(name="Screen Length", command="screen-length 0 temporary", sequence=1, timeout=10),
            Job(name="Display current-config", command="display current-configuration",
                sequence=2, timeout=15, capture=True),
            Job(name="Logout", command="quit", sequence=3, timeout=5, ends_session=True),
        ]
        db.add(worker)
        db.commit()
        print("Worker 'huawei_backup_ssh' criado com 3 jobs.")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.tools")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("genkey")
    sub.add_parser("init-db")
    p_user = sub.add_parser("create-user")
    p_user.add_argument("username")
    p_user.add_argument("role", choices=["admin", "reader"])
    sub.add_parser("seed-huawei")

    args = parser.parse_args()
    if args.cmd == "genkey":
        cmd_genkey()
    elif args.cmd == "init-db":
        cmd_init_db()
    elif args.cmd == "create-user":
        cmd_create_user(args.username, args.role)
    elif args.cmd == "seed-huawei":
        cmd_seed_huawei()


if __name__ == "__main__":
    main()
