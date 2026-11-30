"""
Serviço de Alertas e Inteligência Operacional
=============================================
Transforma leituras de telemetria em:
  * status operacional (NORMAL / ALERTA / CRÍTICO);
  * resumo textual do evento (ponto de integração com o módulo de NLP);
  * recomendação de apoio à decisão para a manutenção;
  * histórico persistido de mudanças de estado.

Arquitetura
-----------
O front-end consome apenas `obter_alertas()`, `atualizar_leituras()` e
`listar_eventos()`. Nenhuma página sabe de onde vem a leitura, como o status é
calculado ou quem escreve o resumo. Quando o modelo de detecção de anomalias e o
pipeline de NLP entrarem no ar, a troca acontece dentro deste módulo.

Mudanças da Sprint 4
--------------------
* As leituras vêm de `telemetry_service` (fonte única). Na Sprint 3 este módulo
  sorteava a sua própria leitura, o que fazia o painel discordar do dashboard.
* O status considera os três sensores com os limites do próprio equipamento.
* O resumo de NLP passou a usar a tendência calculada sobre o histórico real
  (variação das últimas duas horas), em vez de apenas repetir o valor instantâneo.
* O histórico de eventos é persistido em `data/eventos.json`, então sobrevive ao
  recarregamento da página. Na Sprint 3 ele vivia só em `st.session_state`.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from services import telemetry_service as tel
from services.telemetry_service import (
    NOME_SENSOR,
    ROTULOS,
    SENSORES,
    STATUS_ORDEM,
    UNIDADES,
    get_cor_status,
    get_status,
    limites_para,
    status_geral,
)

EVENTOS_PATH = Path(__file__).parent.parent / "data" / "eventos.json"
MAX_EVENTOS = 200

# Identifica a origem do resumo textual exibido na interface. Enquanto o
# pipeline de NLP da disciplina de Processamento de Linguagem Natural não está
# conectado, a interface mostra esta etiqueta ao lado do resumo, para que o
# operador saiba que o texto é gerado por regras e não por modelo.
PROVEDOR_RESUMO = "regras (stub de NLP)"


# ─────────────────────────────── Tendência ───────────────────────────────

def _tendencia(eq: dict, sensor: str, janela_h: int = 2) -> Optional[float]:
    """
    Variação percentual do sensor na última janela de horas, calculada sobre o
    histórico persistido. Devolve None quando não há histórico suficiente.
    """
    df = tel.historico(eq, dias=1)
    if df.empty:
        return None

    corte = datetime.now() - timedelta(hours=janela_h)
    recente = df[df["timestamp"] >= corte][sensor]
    anterior = df[df["timestamp"] < corte][sensor]

    if len(recente) < 2 or len(anterior) < 2:
        return None

    base = float(anterior.mean())
    if base == 0:
        return None
    return round((float(recente.mean()) - base) / base * 100, 1)


def _frase_tendencia(variacao: Optional[float], sensor: str) -> str:
    if variacao is None or abs(variacao) < 3:
        return f"A {NOME_SENSOR[sensor]} está estável nas últimas duas horas."
    direcao = "subiu" if variacao > 0 else "caiu"
    return f"A {NOME_SENSOR[sensor]} {direcao} {abs(variacao)}% nas últimas duas horas."


# ──────────────────────── Resumo textual (NLP) ───────────────────────────

def gerar_resumo_nlp(eq: dict, status: str, sensor: str, leitura: dict, limites: dict) -> str:
    """
    Ponto de integração com o módulo de NLP.

    Contrato de entrada e saída já está fixado: recebe o equipamento, o status, o
    sensor responsável, a leitura e os limites, e devolve uma string em português
    pronta para a interface. Substituir o corpo por uma chamada ao pipeline real
    (resumo abstrativo sobre a janela de telemetria) não exige mudança no
    front-end nem nos componentes.
    """
    valor = leitura[sensor]
    unidade = UNIDADES[sensor]
    lim = limites[sensor]
    tendencia = _frase_tendencia(_tendencia(eq, sensor), sensor)

    if status == "CRÍTICO":
        return (
            f"{eq['tag']} opera com {NOME_SENSOR[sensor]} em nível crítico: "
            f"{valor} {unidade}, acima do limite de {lim['critico']} {unidade}. "
            f"{tendencia} O padrão sugere degradação acelerada e risco de falha."
        )
    if status == "ALERTA":
        return (
            f"{eq['tag']} apresenta desvio de {NOME_SENSOR[sensor]}: {valor} {unidade}, "
            f"acima da faixa normal de {lim['alerta']} {unidade} e ainda abaixo do limite "
            f"crítico de {lim['critico']} {unidade}. {tendencia}"
        )
    return (
        f"{eq['tag']} opera dentro da faixa esperada nos três parâmetros monitorados. "
        f"{tendencia} Nenhum desvio relevante identificado."
    )


# ──────────────────── Recomendação de apoio à decisão ────────────────────

INSPECAO = {
    "temperatura": "térmica (ventilação, carga e rolamentos)",
    "vibracao": "mecânica de vibração (alinhamento, balanceamento e rolamentos)",
    "corrente": "elétrica (carga no eixo, desequilíbrio de fases e isolamento)",
}


def gerar_recomendacao(status: str, sensor: str) -> dict:
    """Card de apoio inicial à decisão, com prioridade e prazo sugerido."""
    if status == "CRÍTICO":
        return {
            "titulo": "Ação imediata recomendada",
            "texto": (
                f"Programar parada e inspeção {INSPECAO[sensor]} no próximo turno. "
                "Operar nesta faixa expõe o ativo a dano permanente."
            ),
            "prioridade": "alta",
            "prazo": "próximo turno",
        }
    if status == "ALERTA":
        return {
            "titulo": "Monitoramento reforçado",
            "texto": (
                f"Agendar inspeção {INSPECAO[sensor]} preventiva e aumentar a frequência "
                "de leitura do ativo até a normalização."
            ),
            "prioridade": "media",
            "prazo": "próximas 48 h",
        }
    return {
        "titulo": "Sem ação necessária",
        "texto": "Manter a rotina normal de monitoramento e a periodicidade atual de inspeção.",
        "prioridade": "baixa",
        "prazo": "rotina",
    }


# ─────────────────────────── Avaliação dos ativos ────────────────────────

def avaliar_equipamento(eq: dict) -> dict:
    """Monta o pacote de alerta de um ativo a partir da última leitura persistida."""
    limites = limites_para(eq)
    leitura = tel.leitura_atual(eq)
    status, sensor = status_geral(leitura, limites)

    return {
        "equipamento": eq,
        "leitura": leitura,
        "limites": limites,
        "status": status,
        "sensor_critico": sensor,
        "cor": get_cor_status(status),
        "resumo_nlp": gerar_resumo_nlp(eq, status, sensor, leitura, limites),
        "provedor_resumo": PROVEDOR_RESUMO,
        "recomendacao": gerar_recomendacao(status, sensor),
        "timestamp": leitura["timestamp"],
        "online": leitura["idade_s"] <= 120,
        "por_sensor": {
            s: {
                "valor": leitura[s],
                "unidade": UNIDADES[s],
                "rotulo": ROTULOS[s],
                "status": get_status(leitura[s], s, limites),
            }
            for s in SENSORES
        },
    }


def obter_alertas(equipamentos: list) -> list:
    """Ponto único de consumo do front-end, ordenado do mais crítico ao saudável."""
    alertas = [avaliar_equipamento(eq) for eq in equipamentos]
    alertas.sort(key=lambda a: (STATUS_ORDEM[a["status"]], a["equipamento"]["tag"]), reverse=True)
    return alertas


# ───────────────────────── Histórico de eventos ──────────────────────────

def listar_eventos(limite: int = 20) -> list:
    if not EVENTOS_PATH.exists() or EVENTOS_PATH.stat().st_size == 0:
        return []
    with open(EVENTOS_PATH, "r", encoding="utf-8") as fp:
        return json.load(fp)[:limite]


def _salvar_eventos(eventos: list) -> None:
    EVENTOS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(EVENTOS_PATH, "w", encoding="utf-8") as fp:
        json.dump(eventos[:MAX_EVENTOS], fp, ensure_ascii=False, indent=2)


def registrar_eventos(novos: list) -> None:
    if not novos:
        return
    _salvar_eventos(novos + listar_eventos(limite=MAX_EVENTOS))


def _ultimo_status(tag: str) -> Optional[str]:
    for evento in listar_eventos(limite=MAX_EVENTOS):
        if evento["tag"] == tag:
            return evento["status"]
    return None


def atualizar_leituras(
    equipamentos: list,
    forcar_anomalia_em: Optional[str] = None,
    sensor_anomalia: str = "vibracao",
) -> tuple[list, list]:
    """
    Avança a telemetria de todos os ativos, reavalia o estado e registra as
    transições no histórico de eventos.

    Devolve `(alertas, novos_eventos)`. É a única função que o painel precisa
    chamar ao clicar em "Atualizar" ou quando o timer dispara.

    `forcar_anomalia_em` recebe uma TAG e injeta um desvio no sensor indicado,
    o que torna a transição NORMAL para ALERTA ou CRÍTICO demonstrável na banca
    sem esperar o acaso da simulação.
    """
    for eq in equipamentos:
        forcar = sensor_anomalia if eq["tag"] == forcar_anomalia_em else None
        tel.avancar_leitura(eq, forcar_anomalia=forcar)

    alertas = obter_alertas(equipamentos)

    novos = []
    for alerta in alertas:
        tag = alerta["equipamento"]["tag"]
        anterior = _ultimo_status(tag)
        if anterior == alerta["status"]:
            continue
        if anterior is None and alerta["status"] == "NORMAL":
            continue
        novos.append(
            {
                "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "tag": tag,
                "status": alerta["status"],
                "status_anterior": anterior or "NORMAL",
                "cor": alerta["cor"],
                "sensor": alerta["sensor_critico"],
                "resumo": alerta["resumo_nlp"],
            }
        )

    registrar_eventos(novos)
    return alertas, novos
