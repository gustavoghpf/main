"""Cifragem de credenciais em repouso.

Resolve o achado crítico nº 1 da auditoria (senhas de equipamentos em texto
puro). Usa Fernet (AES-128-CBC + HMAC-SHA256, do pacote `cryptography`), com a
chave vinda do ambiente (`CBACKUP_FERNET_KEY`) — nunca do banco nem do código.

As senhas dos equipamentos são cifradas ao gravar e só são decifradas em
memória, no momento da conexão SSH.
"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings


def _fernet() -> Fernet:
    key = get_settings().fernet_key
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except (ValueError, TypeError) as exc:
        raise RuntimeError(
            "CBACKUP_FERNET_KEY inválida. Gere uma com "
            "`python -m app.tools genkey`."
        ) from exc


def encrypt(plaintext: str | None) -> str | None:
    """Cifra um segredo. `None`/vazio passam adiante como `None`."""
    if not plaintext:
        return None
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt(token: str | None) -> str | None:
    """Decifra um segredo. `None`/vazio passam adiante como `None`."""
    if not token:
        return None
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError(
            "Falha ao decifrar credencial: chave incorreta ou dado corrompido."
        ) from exc


def generate_key() -> str:
    """Gera uma nova chave Fernet (base64)."""
    return Fernet.generate_key().decode()
