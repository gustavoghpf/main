"""Motor de coleta SSH baseado em Netmiko.

Executa os jobs de um :class:`Worker` na ordem definida contra um
:class:`DeviceTarget` e devolve o resultado. O suporte a Huawei VRP (prompt,
paginacao ``---- More ----``, base de comandos) vem do driver ``huawei`` do
Netmiko, mantido pela comunidade.

Notas de seguranca:
* As credenciais chegam ja decifradas e ficam apenas em memoria; nunca sao
  registradas em log.
* ``session_log`` fica desligado por padrao para nao vazar a configuracao nem
  credenciais em disco.
"""

from __future__ import annotations

import logging

from netmiko import ConnectHandler
from netmiko.exceptions import (
    NetmikoAuthenticationException,
    NetmikoTimeoutException,
)

from .model import CollectResult, DeviceTarget, Worker

log = logging.getLogger(__name__)


def collect(target: DeviceTarget, worker: Worker) -> CollectResult:
    """Conecta no equipamento, roda os jobs e retorna o backup.

    Nao lanca excecao para falhas esperadas (auth/timeout/conexao): o erro
    volta em ``CollectResult.error`` com ``ok=False``, para o agendador tratar.
    """

    connection_params = {
        "device_type": target.device_type,
        "host": target.host,
        "port": target.port,
        "username": target.username,
        "password": target.password,
        # fast_cli=False deixa o Netmiko mais tolerante com equipamentos lentos.
        "fast_cli": False,
    }

    result = CollectResult(host=target.host, ok=False)

    try:
        # ConnectHandler ja executa o session_preparation do driver huawei,
        # que envia "screen-length 0 temporary". Ainda assim rodamos o job
        # explicito para espelhar fielmente o template do time.
        with ConnectHandler(**connection_params) as conn:
            for job in worker.ordered_jobs():
                if job.ends_session:
                    # Comandos como "quit" fecham a sessao: enviamos sem
                    # aguardar novo prompt e deixamos o context manager
                    # encerrar a conexao.
                    conn.write_channel(job.command + "\n")
                    continue

                output = conn.send_command(job.command, read_timeout=job.timeout)
                result.outputs[job.name] = output
                if job.capture:
                    result.config = output.strip()

        if result.config is None:
            result.error = "Nenhum job marcado com capture=True; backup vazio."
            return result

        result.ok = True
        return result

    except NetmikoAuthenticationException:
        result.error = "Falha de autenticacao SSH."
    except NetmikoTimeoutException:
        result.error = "Timeout ao conectar/ler do equipamento."
    except Exception as exc:  # noqa: BLE001 - fronteira: normaliza erro de coleta
        # Mensagem generica; detalhes vao para o log tecnico, sem credenciais.
        log.exception("Erro inesperado coletando %s", target.host)
        result.error = f"Erro inesperado: {type(exc).__name__}"

    return result
