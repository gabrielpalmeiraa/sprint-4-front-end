"""
Testes da API REST do DUO.

Cobrem o que a documentação da Sprint 4 afirma sobre a API: autenticação por
API Key, trace_id em toda resposta, erros no formato amigável e o contrato dos
endpoints de equipamentos, alertas e telemetria.

Rodar:
    python3 -m pytest -q
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("DUO_API_KEY", "duo-dev-key")

from api.main import app  # noqa: E402

CHAVE = {"X-API-Key": os.environ["DUO_API_KEY"]}


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_health_dispensa_credencial(cliente):
    resposta = cliente.get("/health")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "ok"
    assert resposta.headers["X-Trace-Id"]


def test_rota_protegida_exige_api_key(cliente):
    resposta = cliente.get("/v1/equipamentos")
    assert resposta.status_code == 401
    corpo = resposta.json()["erro"]
    assert "X-API-Key" in corpo["mensagem"]
    assert corpo["trace_id"] == resposta.headers["X-Trace-Id"]


def test_api_key_invalida_e_recusada(cliente):
    resposta = cliente.get("/v1/equipamentos", headers={"X-API-Key": "chave-errada"})
    assert resposta.status_code == 401


def test_trace_id_do_cliente_e_propagado(cliente):
    resposta = cliente.get("/health", headers={"X-Trace-Id": "rastro-de-teste"})
    assert resposta.headers["X-Trace-Id"] == "rastro-de-teste"


def test_lista_equipamentos(cliente):
    resposta = cliente.get("/v1/equipamentos", headers=CHAVE)
    assert resposta.status_code == 200
    tags = [eq["tag"] for eq in resposta.json()]
    assert "EQ-001" in tags


def test_filtra_equipamentos_por_planta(cliente):
    resposta = cliente.get("/v1/equipamentos", headers=CHAVE, params={"planta": "Planta Norte · MG"})
    assert resposta.status_code == 200
    assert {eq["planta"] for eq in resposta.json()} == {"Planta Norte · MG"}


def test_tag_inexistente_devolve_erro_amigavel(cliente):
    resposta = cliente.get("/v1/equipamentos/EQ-999", headers=CHAVE)
    assert resposta.status_code == 404
    assert "EQ-999" in resposta.json()["erro"]["mensagem"]


def test_cadastro_invalido_descreve_o_campo(cliente):
    resposta = cliente.post(
        "/v1/equipamentos",
        headers=CHAVE,
        json={"tag": "EQ-TESTE", "modelo": "X", "fabricante": "Y", "potencia_kw": 0,
              "tensao_v": 380, "corrente_a": 10},
    )
    assert resposta.status_code == 422
    assert "potencia_kw" in resposta.json()["erro"]["mensagem"]


def test_tag_duplicada_devolve_conflito(cliente):
    resposta = cliente.post(
        "/v1/equipamentos",
        headers=CHAVE,
        json={"tag": "EQ-001", "modelo": "WEG W22", "fabricante": "WEG", "potencia_kw": 15,
              "tensao_v": 380, "corrente_a": 28.5},
    )
    assert resposta.status_code == 409


def test_alertas_trazem_status_resumo_e_recomendacao(cliente):
    resposta = cliente.get("/v1/alertas", headers=CHAVE)
    assert resposta.status_code == 200
    alerta = resposta.json()[0]
    assert alerta["status"] in ("NORMAL", "ALERTA", "CRÍTICO")
    assert alerta["resumo"]
    assert alerta["recomendacao"]["prioridade"] in ("alta", "media", "baixa")


def test_limites_de_corrente_derivam_da_placa(cliente):
    resposta = cliente.get("/v1/alertas", headers=CHAVE)
    por_tag = {a["tag"]: a for a in resposta.json()}
    # EQ-001 tem 28,5 A nominais: alerta em 90% e crítico em 105%.
    assert por_tag["EQ-001"]["limites"]["corrente"]["alerta"] == pytest.approx(25.7, abs=0.1)
    assert por_tag["EQ-001"]["limites"]["corrente"]["critico"] == pytest.approx(29.9, abs=0.1)


def test_simulacao_de_anomalia_muda_o_estado(cliente):
    resposta = cliente.post(
        "/v1/alertas/atualizar",
        headers=CHAVE,
        json={"forcar_anomalia_em": "EQ-001", "sensor_anomalia": "vibracao"},
    )
    assert resposta.status_code == 200
    alerta = next(a for a in resposta.json()["alertas"] if a["tag"] == "EQ-001")
    assert alerta["status"] in ("ALERTA", "CRÍTICO")
    assert alerta["sensor_critico"] == "vibracao"


def test_simulacao_em_tag_inexistente_devolve_404(cliente):
    resposta = cliente.post(
        "/v1/alertas/atualizar", headers=CHAVE, json={"forcar_anomalia_em": "EQ-404"}
    )
    assert resposta.status_code == 404


def test_telemetria_devolve_serie_e_limites(cliente):
    resposta = cliente.get("/v1/telemetria/EQ-001", headers=CHAVE, params={"dias": 2})
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["total_leituras"] > 0
    assert corpo["limites"]["vibracao"]["critico"] == 7.1


def test_registro_de_leitura_manual(cliente):
    resposta = cliente.post(
        "/v1/telemetria/EQ-001",
        headers=CHAVE,
        json={"temperatura": 44.2, "vibracao": 3.1, "corrente": 17.0},
    )
    assert resposta.status_code == 201
    assert resposta.json()["temperatura"] == 44.2

    atual = cliente.get("/v1/telemetria/EQ-001/atual", headers=CHAVE).json()
    assert atual["temperatura"] == 44.2


def test_feedback_registrado_com_trace_id(cliente):
    resposta = cliente.post(
        "/v1/feedback",
        headers=CHAVE,
        json={"tag": "EQ-001", "status": "ALERTA", "resumo": "texto avaliado", "util": True},
    )
    assert resposta.status_code == 201
    assert resposta.json()["trace_id"]

    listagem = cliente.get("/v1/feedback", headers=CHAVE).json()
    assert listagem["estatisticas"]["total"] >= 1
