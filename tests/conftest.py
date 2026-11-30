"""
Isolamento dos testes
=====================
Os serviços gravam em `data/*.json`. Para que a suíte não suje os dados da
aplicação (nem dependa do que já existe lá), cada execução aponta os caminhos de
persistência para um diretório temporário, partindo de uma cópia do cadastro
real de equipamentos.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


@pytest.fixture(scope="session", autouse=True)
def dados_isolados(tmp_path_factory):
    from services import alert_service, equipment_service, feedback_service
    from services import telemetry_service as tel

    destino = tmp_path_factory.mktemp("duo-data")
    shutil.copy(RAIZ / "data" / "equipamentos.json", destino / "equipamentos.json")
    (destino / "telemetria.json").write_text("{}", encoding="utf-8")
    (destino / "eventos.json").write_text("[]", encoding="utf-8")
    (destino / "feedback.json").write_text("[]", encoding="utf-8")

    equipment_service.DATA_PATH = destino / "equipamentos.json"
    tel.DATA_PATH = destino / "telemetria.json"
    alert_service.EVENTOS_PATH = destino / "eventos.json"
    feedback_service.FEEDBACK_PATH = destino / "feedback.json"

    yield destino

    # Deixa registrado o estado final, útil para inspecionar uma falha.
    (destino / "resumo.json").write_text(
        json.dumps({"arquivos": sorted(p.name for p in destino.iterdir())}, indent=2),
        encoding="utf-8",
    )
