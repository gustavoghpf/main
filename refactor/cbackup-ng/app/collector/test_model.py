"""Testes do modelo de coleta (sem dependencia de Netmiko)."""

from .model import HUAWEI_BACKUP_WORKER, Job, Worker


def test_ordered_jobs_respeita_sequence():
    worker = Worker(
        name="t",
        jobs=[
            Job("c", "cmd3", sequence=3),
            Job("a", "cmd1", sequence=1),
            Job("b", "cmd2", sequence=2),
        ],
    )
    assert [j.command for j in worker.ordered_jobs()] == ["cmd1", "cmd2", "cmd3"]


def test_worker_huawei_reflete_template_atual():
    jobs = HUAWEI_BACKUP_WORKER.ordered_jobs()
    assert [j.command for j in jobs] == [
        "screen-length 0 temporary",
        "display current-configuration",
        "quit",
    ]
    # Apenas o "display current-configuration" e o artefato de backup.
    captura = [j for j in jobs if j.capture]
    assert len(captura) == 1
    assert captura[0].command == "display current-configuration"
    assert captura[0].timeout == 15  # 15000 ms do template atual
    # O ultimo job encerra a sessao.
    assert jobs[-1].ends_session is True
