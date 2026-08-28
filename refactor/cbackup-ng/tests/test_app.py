"""Testes de fumaça: cifragem, dedupe/diff, autenticação e RBAC."""

from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from app.crypto import decrypt, encrypt
from app.db import SessionLocal, init_db
from app.main import app
from app.models import Credential, Device, Role, User, Worker
from app.security import hash_password
from app.services.backup_service import store_backup, unified_diff
from app.tools import cmd_seed_huawei


@pytest.fixture(scope="module")
def client():
    init_db()
    cmd_seed_huawei()
    db = SessionLocal()
    if not db.query(User).filter_by(username="tester").first():
        db.add(
            User(
                username="tester",
                password_hash=hash_password("Senha@Forte1"),
                role=Role.admin,
            )
        )
        db.commit()
    db.close()
    return TestClient(app)


def test_credencial_cifrada_em_repouso():
    token = encrypt("S3nh4")
    assert token is not None and token != "S3nh4"
    assert decrypt(token) == "S3nh4"
    assert encrypt(None) is None and decrypt(None) is None


def test_backup_dedupe_e_diff():
    init_db()
    db = SessionLocal()
    cred = Credential(name="c-test", ssh_login="u", port=22)
    cred.set_ssh_password("p")
    w = Worker(name="w-test")
    db.add_all([cred, w])
    db.flush()
    dev = Device(hostname="h", ip="10.9.9.9", credential_id=cred.id, worker_id=w.id)
    db.add(dev)
    db.commit()

    _, ch1 = store_backup(db, dev, "a\nb\n")
    db.commit()
    _, ch2 = store_backup(db, dev, "a\nc\n")
    db.commit()
    _, ch3 = store_backup(db, dev, "a\nc\n")
    db.commit()
    assert ch1 is True and ch2 is True and ch3 is False

    diff = unified_diff("a\nb", "a\nc")
    assert "-b" in diff and "+c" in diff
    db.close()


def test_login_e_protecao_de_rotas(client):
    assert client.get("/devices").status_code == 401

    r = client.post(
        "/login",
        data={"username": "tester", "password": "errada"},
        follow_redirects=False,
    )
    assert r.status_code == 303 and r.headers["location"] == "/login"

    r = client.post(
        "/login",
        data={"username": "tester", "password": "Senha@Forte1"},
        follow_redirects=False,
    )
    assert r.status_code == 303 and r.headers["location"] == "/"

    r = client.get("/devices")
    assert r.status_code == 200 and "Equipamentos" in r.text
