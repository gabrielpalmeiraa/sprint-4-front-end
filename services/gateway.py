"""
Fachada de origem de dados
==========================
Camada única que o front-end consulta. Ela decide, por configuração, se os dados
vêm do repositório local em JSON ou da API REST, e é o que permite migrar a
solução para a arquitetura cliente/servidor sem tocar nas telas.

Degradação graciosa
-------------------
Se a API estiver fora do ar ou recusar a credencial, a fachada registra o erro
(mensagem pronta e trace_id) e volta a servir os dados locais, em vez de deixar a
interface quebrar na frente do operador. As páginas consultam `ultimo_erro()`
para mostrar o aviso.
"""

from __future__ import annotations

from typing import Optional

from services import alert_service, api_client, equipment_service, settings
from services import telemetry_service as tel

_ultimo_erro: Optional[dict] = None


def ultimo_erro() -> Optional[dict]:
    """Último problema de comunicação com a API, ou None."""
    return _ultimo_erro


def _registrar_erro(exc: api_client.ApiIndisponivel) -> None:
    global _ultimo_erro
    _ultimo_erro = {"mensagem": exc.mensagem, "trace_id": exc.trace_id}


def _limpar_erro() -> None:
    global _ultimo_erro
    _ultimo_erro = None


def origem_efetiva() -> str:
    """Origem realmente em uso, considerando eventual queda da API."""
    if settings.usar_api() and _ultimo_erro is None:
        return settings.ORIGEM_API
    return settings.ORIGEM_LOCAL


# ─────────────────────────── Equipamentos ────────────────────────────────

def listar_equipamentos() -> list:
    if settings.usar_api():
        try:
            equipamentos = [equipment_service.normalizar(eq) for eq in api_client.listar_equipamentos()]
            _limpar_erro()
            return equipamentos
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    return equipment_service.listar_equipamentos()


def cadastrar_equipamento(dados: dict) -> dict:
    if settings.usar_api():
        try:
            eq = api_client.cadastrar_equipamento(dados)
            _limpar_erro()
            return equipment_service.normalizar(eq)
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    eq = equipment_service.cadastrar_equipamento(dados)
    tel.garantir_historico([eq])
    return eq


def atualizar_equipamento(eq_id: str, tag: str, dados: dict) -> dict:
    if settings.usar_api():
        try:
            eq = api_client.atualizar_equipamento(tag, dados)
            _limpar_erro()
            return equipment_service.normalizar(eq)
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    return equipment_service.atualizar_equipamento(eq_id, dados)


# ───────────────────────────── Alertas ───────────────────────────────────

def obter_alertas(equipamentos: list) -> list:
    if settings.usar_api():
        try:
            alertas = api_client.obter_alertas()
            _limpar_erro()
            tags = {eq["tag"] for eq in equipamentos}
            return [a for a in alertas if a["equipamento"]["tag"] in tags]
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    return alert_service.obter_alertas(equipamentos)


def atualizar_leituras(
    equipamentos: list,
    forcar_anomalia_em: Optional[str] = None,
    sensor_anomalia: str = "vibracao",
) -> tuple:
    if settings.usar_api():
        try:
            alertas, eventos = api_client.atualizar_leituras(forcar_anomalia_em, sensor_anomalia)
            _limpar_erro()
            tags = {eq["tag"] for eq in equipamentos}
            return [a for a in alertas if a["equipamento"]["tag"] in tags], eventos
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    return alert_service.atualizar_leituras(
        equipamentos,
        forcar_anomalia_em=forcar_anomalia_em,
        sensor_anomalia=sensor_anomalia,
    )


def listar_eventos(limite: int = 20) -> list:
    if settings.usar_api():
        try:
            eventos = api_client.listar_eventos(limite)
            _limpar_erro()
            return eventos
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    return alert_service.listar_eventos(limite=limite)


# ───────────────────────────── Feedback ──────────────────────────────────

def registrar_feedback(payload: dict) -> dict:
    if settings.usar_api():
        try:
            resposta = api_client.registrar_feedback(payload)
            _limpar_erro()
            return resposta
        except api_client.ApiIndisponivel as exc:
            _registrar_erro(exc)
    from services.feedback_service import registrar_feedback as registrar_local

    return registrar_local(
        tag=payload["tag"],
        status=payload["status"],
        resumo=payload["resumo"],
        util=payload["util"],
        provedor=payload.get("provedor", "regras (stub de NLP)"),
        comentario=payload.get("comentario", ""),
    )
