# cBackup NG — Proposta de reescrita enxuta (foco Huawei/SSH)

> Decisões já tomadas: **reescrita enxuta** focada no caso de uso real (backup
> de equipamentos Huawei via SSH) e **código-fonte em repositório novo**.
> Este documento propõe a arquitetura para validação antes de gerar código.

## 1. Objetivo e escopo

Reconstruir apenas o que é usado de fato, com um stack único, moderno e
sustentável, corrigindo por construção as vulnerabilidades da versão 1.1.2.

**No escopo (MVP):**

1. Inventário de equipamentos (Huawei): IP, porta, perfil de credencial, modelo.
2. Credenciais **cifradas em repouso**, decifradas só no momento do uso.
3. Coleta por SSH: executar comandos de um **template de script** (equivalente ao
   "modelo personalizado" atual) e capturar a configuração.
4. Versionamento dos backups com histórico e **diff** entre coletas.
5. Agendamento periódico + execução manual sob demanda.
6. Interface web: login, lista de equipamentos, status das coletas, visualização
   e comparação de backups.
7. Autenticação forte (hash Argon2, rate limiting, 2FA opcional) e RBAC simples.

**Fora do escopo inicial (adicionar depois se necessário):** múltiplos
fabricantes, SNMP/descoberta de topologia, Telnet, sistema de plugins.

## 2. Stack recomendado

**Recomendação: Python 3.12 + FastAPI + Netmiko/Scrapli.**

Justificativa objetiva:

- O ecossistema de automação de rede mais maduro é em Python. **Netmiko** e
  **Scrapli** têm suporte de primeira classe a Huawei VRP, incluindo o
  tratamento de prompt e da paginação `---- More ----` — exatamente o que o
  daemon Java fazia à mão. Isso substitui o `cbackup.jar` (sem fontes) por
  bibliotecas mantidas.
- FastAPI dá API + validação (Pydantic) com pouco código; casa com a interface
  web e com uma futura API pública.
- Um só runtime (Python) elimina a divisão PHP + Java, reduzindo superfície de
  código e de ataque.

Demais componentes:

| Camada | Escolha | Observação |
|---|---|---|
| Banco | PostgreSQL | via SQLAlchemy/SQLModel + Alembic (migrações) |
| Coleta SSH | Netmiko (ou Scrapli) | driver `huawei` / `huawei_vrp` |
| Cifra de credenciais | `cryptography` (Fernet/AES-GCM) ou libsodium | chave via env/KMS, fora do banco |
| Agendamento | APScheduler (simples) ou Celery+Redis (escala) | começar com APScheduler |
| Versionamento de backups | Git via GitPython + histórico em banco | mantém o modelo que já funcionava |
| Front-end | HTMX + Jinja2 (enxuto) ou SPA Vue/React | HTMX reduz complexidade no MVP |
| Auth | sessão ou JWT; Argon2; TOTP opcional | rate limiting no login |
| Empacotamento | Docker + docker-compose | ambiente reproduzível |
| Qualidade | pytest, ruff, mypy, CI (GitHub Actions) | desde o primeiro commit |

**Alternativas** (caso o time prefira): **Go** (binário único, bom para o
agente de coleta) ou **Node/TypeScript**. Ambos são viáveis, mas com suporte a
VRP menos pronto que o Python — exigiriam mais código próprio na coleta.

## 3. Arquitetura

```
+-------------+      HTTPS      +------------------+
|  Navegador  | <-------------> |   API/Web (FastAPI)
+-------------+                 |  - auth + RBAC
                                |  - CRUD inventário/credenciais
                                |  - visualização/diff de backups
                                +---------+--------+
                                          |
                     +--------------------+--------------------+
                     |                    |                    |
              PostgreSQL           Agendador             Coletor (Netmiko)
        (inventário, credenciais   (APScheduler:         - SSH no equipamento
         cifradas, metadados,       dispara coletas)     - roda template
         histórico)                                      - salva config + git
```

Diferente da versão atual, **não há daemon separado sem fontes**: a coleta é um
módulo Python do mesmo projeto, testável e versionado.

## 4. Modelo de dados (inicial)

- `device` — id, hostname, ip, port, vendor(=huawei), model, credential_id, enabled.
- `credential` — id, name, ssh_login, **ssh_password_enc** (cifrado),
  **enable_password_enc** (cifrado). Nunca em texto puro.
- `script_template` — id, name, comandos/sequência de coleta (o "modelo").
- `backup` — id, device_id, collected_at, status, path/commit_hash, size.
- `user` — id, username, **password_hash (Argon2)**, role, totp_secret(enc), enabled.
- `job_run` — histórico de execuções (início, fim, resultado, log).

## 5. Desenho de segurança (correções por construção)

Mapeamento direto para os achados da auditoria:

| Achado (v1.1.2) | Como é resolvido no NG |
|---|---|
| Credenciais em texto puro | Campos cifrados (AES-GCM/Fernet); chave fora do banco; decifra só em memória no momento da conexão |
| `cookieValidationKey` fixa | Segredos gerados por instância; nada padrão no código |
| Tokens com `mt_rand()` | `secrets`/`random_bytes`; tokens rotacionáveis |
| Dependências antigas | Stack atual + `lock` versionado + varredura (pip-audit) no CI |
| Login fraco | Argon2, política de senha, rate limiting, 2FA opcional |
| debug/gii abertos | Sem painéis de debug expostos; config por ambiente |

## 6. Plano de entrega incremental

1. **Marco 1 — Esqueleto + coleta provada.** Repo novo, CI, docker-compose,
   modelo de dados mínimo, e um coletor que conecta em um Huawei de teste, roda
   `display current-configuration` (ou o template) e salva o resultado cifrando
   as credenciais. Prova a viabilidade ponta a ponta.
2. **Marco 2 — Inventário + agendamento + histórico/diff** com interface web
   mínima (login + lista + visualização).
3. **Marco 3 — Endurecimento**: 2FA, RBAC, auditoria, empacotamento, migração
   dos dados do sistema atual.

## 7. Ponto a confirmar

Confirmar o **stack** (recomendado: Python/FastAPI + Netmiko) ou indicar
preferência do time (Go, Node, ou continuar em PHP moderno). A partir da
confirmação, inicio o **Marco 1** (esqueleto do repositório novo).
