"""
Observabilidade da API
======================
Middleware de contexto de requisição.

Cada requisição recebe um `trace_id`: se o cliente enviar `X-Trace-Id`, o valor
é reaproveitado; caso contrário a API gera um. O identificador volta no header
da resposta, aparece no corpo de qualquer erro e é escrito no log junto com
rota, status e duração. É o que permite pegar uma reclamação do operador ("o
painel mostrou um alerta estranho às 14h32") e encontrar exatamente a chamada
que originou aquela tela.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("duo.api")

HEADER_TRACE = "X-Trace-Id"
_trace_id: ContextVar[str] = ContextVar("trace_id", default="-")


def trace_id_atual() -> str:
    return _trace_id.get()


class ContextoRequisicaoMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        trace = request.headers.get(HEADER_TRACE) or str(uuid.uuid4())
        token = _trace_id.set(trace)
        inicio = time.perf_counter()
        try:
            resposta = await call_next(request)
        except Exception:
            duracao_ms = (time.perf_counter() - inicio) * 1000
            logger.exception(
                "falha trace_id=%s %s %s duracao_ms=%.1f",
                trace,
                request.method,
                request.url.path,
                duracao_ms,
            )
            raise
        finally:
            _trace_id.reset(token)

        duracao_ms = (time.perf_counter() - inicio) * 1000
        resposta.headers[HEADER_TRACE] = trace
        resposta.headers["X-Response-Time-ms"] = f"{duracao_ms:.1f}"
        logger.info(
            "trace_id=%s %s %s status=%s duracao_ms=%.1f",
            trace,
            request.method,
            request.url.path,
            resposta.status_code,
            duracao_ms,
        )
        return resposta
