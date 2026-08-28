# cBackup NG

Reescrita enxuta do cBackup, focada em **backup de configuração de equipamentos
Huawei via SSH**. Stack único em Python (FastAPI + Netmiko), com as
vulnerabilidades da versão 1.x corrigidas por construção.

## Principais decisões de segurança

- **Credenciais cifradas em repouso** (Fernet); a senha só é decifrada em
  memória, no momento da conexão. Corrige o achado crítico de senhas em texto
  puro.
- **Sem segredos no código**: `CBACKUP_SECRET_KEY` e `CBACKUP_FERNET_KEY` vêm do
  ambiente e a aplicação recusa iniciar sem eles.
- **Senhas de usuário com Argon2id**, sem o limite antigo de 16 caracteres.
- **Rate limiting** de login com bloqueio temporário; RBAC (`admin`/`reader`).
- Coleta por motor genérico de *jobs* (sem driver hardcoded), espelhando o
  template Huawei atual: `screen-length 0 temporary` → `display
  current-configuration` → `quit`.

## Estrutura

```
app/
  config.py     # settings via ambiente (sem defaults de segredo)
  db.py         # engine/sessão SQLAlchemy 2.0
  crypto.py     # cifragem Fernet das credenciais
  security.py   # Argon2, sessão, rate limiting, RBAC
  models.py     # user, credential, worker/job, device, backup, job_run
  collector/    # motor de coleta (Netmiko) + modelo Worker/Job + testes
  services/     # coleta+persistência, dedupe e diff
  scheduler.py  # APScheduler (coletas periódicas) + run-now
  routers/      # auth, devices, credentials, workers, backups
  templates/    # interface web (Bootstrap 5)
  tools.py      # CLI: genkey, init-db, create-user, seed-huawei
tests/          # testes de fumaça (auth, cifragem, dedupe, diff)
```

## Início rápido (local, SQLite)

```bash
cd refactor/cbackup-ng
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# 1) Gerar segredos e criar o .env
python -m app.tools genkey >> .env          # gera SECRET_KEY e FERNET_KEY
echo "CBACKUP_DATABASE_URL=sqlite:///./cbackup.db" >> .env

# 2) Banco, worker Huawei e usuário admin
python -m app.tools init-db
python -m app.tools seed-huawei
CBACKUP_NEW_USER_PASSWORD='TroqueEsta@Senha1' python -m app.tools create-user admin admin

# 3) Subir a aplicação
uvicorn app.main:app --reload
# acesse http://127.0.0.1:8000/login
```

## Produção (Docker + PostgreSQL)

```bash
python -m app.tools genkey            # copie as duas chaves para o .env
# defina no .env: CBACKUP_SECRET_KEY, CBACKUP_FERNET_KEY, POSTGRES_PASSWORD
docker compose up -d --build
docker compose exec web python -m app.tools seed-huawei
docker compose exec -e CBACKUP_NEW_USER_PASSWORD='...' web \
    python -m app.tools create-user admin admin
```

Rode sempre **atrás de um proxy TLS** (nginx/traefik) e, nesse caso, ative
`https_only` no cookie de sessão (`app/main.py`).

## Testes

```bash
pip install pytest httpx ruff
pytest -q
ruff check .
```

## Estado atual e próximos passos

Implementado e testado: autenticação, RBAC, cifragem de credenciais, CRUD de
equipamentos/credenciais/workers, agendamento, persistência com dedupe por
hash e diff entre coletas.

**Ainda não validado contra um Huawei real** — a coleta via Netmiko depende de
um equipamento de laboratório (ou mock do canal). Próximos itens sugeridos:
migrações com Alembic, 2FA (TOTP), exportação opcional dos backups para Git, e
importação dos dados da instalação 1.x.
