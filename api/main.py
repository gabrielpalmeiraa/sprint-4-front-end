"""
API REST do DUO (protótipo da seção "Ir além")
==============================================
Separa o back-end do front-end sem reescrever a regra de negócio: os endpoints
consomem os mesmos serviços (`services/`) que a interface Streamlit já usava,
que foram desenhados desde a Sprint 1 para não depender do Streamlit. Isso é a
prova prática do desacoplamento: nenhuma linha de `services/` precisou mudar
para a API existir.

Como subir
----------
    export DUO_API_KEY=duo-dev-key
    python3 -m uvicorn api.main:app --reload --port 8000

Documentação interativa em http://localhost:8000/docs

Para a interface Streamlit consumir a API em vez do JSON local:

    export DUO_DATA_SOURCE=api
    export DUO_API_URL=http://localhost:8000
    export DUO_API_KEY=duo-dev-key
    python3 -m streamlit run app.py
"""

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.observabilidade import ContextoRequisicaoMiddleware, trace_id_atual
from api.routers import alertas, equipamentos, feedback, telemetria
from api.security import validar_api_key

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(
    title="DUO · API do Gêmeo Digital",
    version="1.0.0",
    description=(
        "Back-end do gêmeo digital de motores da linha de beneficiamento de café. "
        "Autenticação por API Key no header X-API-Key. Toda resposta carrega o header "
        "X-Trace-Id, repetido no corpo dos erros para rastreamento."
    ),
)

app.add_middleware(ContextoRequisicaoMiddleware)


# ───────────────────────── Erros amigáveis ───────────────────────────────
# Toda falha sai no mesmo formato, em português e com o trace_id, para que a
# interface possa mostrar uma mensagem útil ao operador em vez de um stack trace.

def _erro(codigo: int, mensagem: str) -> JSONResponse:
    return JSONResponse(
        status_code=codigo,
        content={"erro": {"codigo": codigo, "mensagem": mensagem, "trace_id": trace_id_atual()}},
    )


@app.exception_handler(StarletteHTTPException)
async def tratar_http(_: Request, exc: StarletteHTTPException):
    return _erro(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def tratar_validacao(_: Request, exc: RequestValidationError):
    problemas = []
    for erro in exc.errors():
        campo = ".".join(str(parte) for parte in erro["loc"] if parte != "body")
        problemas.append(f"{campo or 'corpo'}: {erro['msg']}")
    return _erro(422, "Dados inválidos no pedido. " + "; ".join(problemas))


@app.exception_handler(Exception)
async def tratar_inesperado(_: Request, __: Exception):
    return _erro(
        500,
        "Falha inesperada ao processar o pedido. Informe o trace_id ao suporte para rastrear o evento.",
    )


# ───────────────────────────── Rotas ─────────────────────────────────────

@app.get("/health", tags=["infra"], summary="Sonda de disponibilidade (sem autenticação)")
async def health():
    return {"status": "ok", "trace_id": trace_id_atual()}


for roteador in (equipamentos.router, alertas.router, telemetria.router, feedback.router):
    app.include_router(roteador, dependencies=[Depends(validar_api_key)])
