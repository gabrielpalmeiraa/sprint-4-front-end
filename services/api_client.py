"""
Cliente HTTP da API do DUO
==========================
Adaptador usado pelo front-end quando `DUO_DATA_SOURCE=api`.

Traduz as respostas da API de volta para as estruturas que as páginas já
esperam, então a troca de origem de dados não exige mudança em nenhuma tela. O
erro é tratado aqui, em uma exceção única (`ApiIndisponivel`), com a mensagem já
pronta para exibição e o trace_id devolvido pela API, quando houver.
"""

from __future__ import annotations

from typing import Optional

import httpx

from services import settings


class ApiIndisponivel(RuntimeError):
    """Falha de comunicação ou de contrato com a API, com mensagem pronta para a interface."""

    def __init__(self, mensagem: str, trace_id: Optional[str] = None):
        super().__init__(mensagem)
        self.mensagem = mensagem
        self.trace_id = trace_id


def _cabecalhos() -> dict:
    return {"X-API-Key": settings.api_key(), "Accept": "application/json"}


def _requisitar(metodo: str, caminho: str, **kwargs) -> dict | list:
    url = f"{settings.api_url()}{caminho}"
    try:
        with httpx.Client(timeout=settings.timeout_s()) as cliente:
            resposta = cliente.request(metodo, url, headers=_cabecalhos(), **kwargs)
    except httpx.HTTPError as exc:
        raise ApiIndisponivel(
            f"Não foi possível falar com a API em {settings.api_url()}. Detalhe técnico: {exc}"
        ) from exc

    trace_id = resposta.headers.get("X-Trace-Id")

    if resposta.status_code >= 400:
        mensagem = f"A API respondeu {resposta.status_code}."
        try:
            corpo = resposta.json()
            mensagem = corpo.get("erro", {}).get("mensagem", mensagem)
            trace_id = corpo.get("erro", {}).get("trace_id", trace_id)
        except ValueError:
            pass
        raise ApiIndisponivel(mensagem, trace_id)

    return resposta.json()


# ─────────────────────────── Equipamentos ────────────────────────────────

def listar_equipamentos() -> list:
    return _requisitar("GET", "/v1/equipamentos")


def cadastrar_equipamento(dados: dict) -> dict:
    return _requisitar("POST", "/v1/equipamentos", json=dados)


def atualizar_equipamento(tag: str, dados: dict) -> dict:
    return _requisitar("PUT", f"/v1/equipamentos/{tag}", json=dados)


# ───────────────────────────── Alertas ───────────────────────────────────

def _para_formato_interno(alerta: dict) -> dict:
    """Reconstrói o dicionário de alerta no formato que os componentes consomem."""
    return {
        "equipamento": {
            "tag": alerta["tag"],
            "modelo": alerta["modelo"],
            "fabricante": alerta.get("fabricante", ""),
            "planta": alerta.get("planta"),
            "area": alerta.get("area"),
        },
        "leitura": alerta["leitura"],
        "limites": alerta["limites"],
        "status": alerta["status"],
        "sensor_critico": alerta["sensor_critico"],
        "cor": alerta["cor"],
        "resumo_nlp": alerta["resumo"],
        "provedor_resumo": alerta["provedor_resumo"],
        "recomendacao": alerta["recomendacao"],
        "timestamp": alerta["timestamp"],
        "online": alerta["online"],
        "por_sensor": {
            sensor: {
                "valor": alerta["leitura"][sensor],
                "unidade": unidade,
                "rotulo": rotulo,
                "status": _status_sensor(alerta["leitura"][sensor], alerta["limites"][sensor]),
            }
            for sensor, unidade, rotulo in (
                ("temperatura", "°C", "Temperatura"),
                ("vibracao", "mm/s", "Vibração"),
                ("corrente", "A", "Corrente"),
            )
        },
    }


def _status_sensor(valor: float, limite: dict) -> str:
    if valor >= limite["critico"]:
        return "CRÍTICO"
    if valor >= limite["alerta"]:
        return "ALERTA"
    return "NORMAL"


def obter_alertas() -> list:
    dados = _requisitar("GET", "/v1/alertas")
    return [_para_formato_interno(a) for a in dados]


def atualizar_leituras(forcar_anomalia_em: Optional[str] = None, sensor: str = "vibracao") -> tuple:
    corpo = {"forcar_anomalia_em": forcar_anomalia_em, "sensor_anomalia": sensor}
    dados = _requisitar("POST", "/v1/alertas/atualizar", json=corpo)
    return [_para_formato_interno(a) for a in dados["alertas"]], dados["novos_eventos"]


def listar_eventos(limite: int = 20) -> list:
    return _requisitar("GET", "/v1/eventos", params={"limite": limite})


# ───────────────────────────── Feedback ──────────────────────────────────

def registrar_feedback(payload: dict) -> dict:
    return _requisitar("POST", "/v1/feedback", json=payload)
