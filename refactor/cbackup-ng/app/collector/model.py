"""Modelo de coleta do cBackup NG.

Reproduz a abstração usada na ferramenta atual: um *Worker* SSH é uma
sequência ordenada de *Jobs*, cada um com um comando e um timeout. Em vez de
codificar a lógica Huawei diretamente, o motor de coleta (``ssh.py``) apenas
executa os jobs na ordem definida. Isso equivale ao "modelo de script
personalizado" da versao 1.x, porem versionado em codigo e testavel.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Job:
    """Um passo da sequencia de coleta.

    :param name:      rotulo do job (ex.: "Display current-config").
    :param command:   comando enviado ao equipamento.
    :param sequence:  ordem de execucao (crescente).
    :param timeout:   tempo maximo de leitura da resposta, em segundos.
    :param capture:   se ``True``, a saida deste job e o artefato de backup.
    :param ends_session: se ``True`` (ex.: ``quit``), encerra a sessao; o
                      comando e enviado sem aguardar novo prompt.
    """

    name: str
    command: str
    sequence: int
    timeout: int = 10
    capture: bool = False
    ends_session: bool = False


@dataclass(frozen=True)
class Worker:
    """Conjunto ordenado de jobs para um tipo de coleta."""

    name: str
    jobs: list[Job] = field(default_factory=list)

    def ordered_jobs(self) -> list[Job]:
        return sorted(self.jobs, key=lambda j: j.sequence)


@dataclass(frozen=True)
class DeviceTarget:
    """Alvo da coleta. As credenciais chegam ja decifradas e nunca sao logadas."""

    host: str
    username: str
    password: str
    port: int = 22
    device_type: str = "huawei"


@dataclass
class CollectResult:
    """Resultado de uma coleta."""

    host: str
    ok: bool
    config: str | None = None
    outputs: dict[str, str] = field(default_factory=dict)
    error: str | None = None


# Worker padrao equivalente ao "Huawei-Backup-Worker" atual (ver captura do
# time): screen-length -> display current-configuration -> quit.
HUAWEI_BACKUP_WORKER = Worker(
    name="huawei_backup_ssh",
    jobs=[
        Job("Screen Length", "screen-length 0 temporary", sequence=1, timeout=10),
        Job("Display current-config", "display current-configuration",
            sequence=2, timeout=15, capture=True),
        Job("Logout", "quit", sequence=3, timeout=5, ends_session=True),
    ],
)
