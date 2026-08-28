# cBackup NG — semente do Marco 1 (coletor)

Prova de conceito da reescrita enxuta (Python/FastAPI + Netmiko), focada em
backup de Huawei via SSH. Esta pasta contém apenas o **motor de coleta**; o
restante (API, banco, agendador, interface) entra nos próximos marcos e no
repositório definitivo.

## Estrutura

- `collector/model.py` — modelo `Worker`/`Job` que espelha o template atual
  (Worker SSH com jobs ordenados por *sequence*). Sem dependências externas.
- `collector/ssh.py` — motor que executa os jobs via Netmiko e devolve o
  backup. As credenciais chegam já decifradas, ficam só em memória e nunca são
  logadas.
- `collector/test_model.py` — testes do modelo (rodam sem Netmiko).
- `requirements.txt` — dependências do coletor.

## Worker Huawei

`HUAWEI_BACKUP_WORKER` reproduz a sequência em uso:

1. `screen-length 0 temporary` — desliga a paginação.
2. `display current-configuration` — coleta a config (timeout 15 s).
3. `quit` — encerra a sessão.

## Como testar

Modelo (sem device):

```bash
python3 -c "from collector import test_model as t; \
t.test_ordered_jobs_respeita_sequence(); \
t.test_worker_huawei_reflete_template_atual(); print('OK')"
```

Coleta real (requer `pip install -r requirements.txt` e um Huawei de
laboratório — **não usar equipamento de produção sem aval da infraestrutura**):

```python
from collector.model import DeviceTarget, HUAWEI_BACKUP_WORKER
from collector.ssh import collect

alvo = DeviceTarget(host="10.0.0.1", username="backup", password="...")
res = collect(alvo, HUAWEI_BACKUP_WORKER)
print(res.ok, res.error, len(res.config or ""))
```

## Status

Motor de jobs implementado e testado no nível de modelo. A coleta via Netmiko
ainda **não foi validada contra um equipamento real** — próximo passo do
Marco 1, junto com cifragem das credenciais e persistência do backup.
