"""
Serviço de Telemetria
=====================
Fonte ÚNICA de verdade para leituras de sensores do projeto DUO.

Por que este módulo existe (Sprint 4)
-------------------------------------
Até a Sprint 3 havia dois geradores de leituras independentes:
`data_generator.gerar_historico()` (usado pelo dashboard e pela navegação por
planta) e `alert_service._leitura_base_normal()` (usado pelo Painel de Alertas).
O resultado era que o mesmo equipamento podia aparecer como CRÍTICO no painel e
NORMAL no dashboard, porque cada tela sorteava a sua própria leitura.

Agora existe um único repositório de telemetria, persistido em
`data/telemetria.json`. Todas as telas leem desse repositório, e a simulação
avança o estado do ativo em um ponto só: `avancar_leitura()`. Isso resolve a
inconsistência entre telas, atende ao requisito da Sprint 2 de consumir dados
históricos armazenados (e não gerados em memória a cada execução) e mantém o
front-end desacoplado da origem do dado: quando o ESP32 e o modelo analítico
estiverem publicando leituras reais, basta trocar a implementação de
`avancar_leitura()` / `carregar_serie()` sem alterar nenhuma página.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd

DATA_PATH = Path(__file__).parent.parent / "data" / "telemetria.json"

SENSORES = ("temperatura", "vibracao", "corrente")

UNIDADES = {"temperatura": "°C", "vibracao": "mm/s", "corrente": "A"}
ROTULOS = {"temperatura": "Temperatura", "vibracao": "Vibração", "corrente": "Corrente"}
NOME_SENSOR = {"temperatura": "temperatura", "vibracao": "vibração", "corrente": "corrente"}

CORES_STATUS = {"NORMAL": "#2ecc71", "ALERTA": "#f39c12", "CRÍTICO": "#e74c3c"}
STATUS_ORDEM = {"CRÍTICO": 3, "ALERTA": 2, "NORMAL": 1}

# Faixa saudável usada como baseline da simulação (média, desvio).
BASELINE = {
    "temperatura": (43.0, 2.5),
    "corrente": (0.60, 0.04),  # fração da corrente nominal do equipamento
}

# A vibração saudável é expressa como fração do limite de alerta do próprio
# ativo, e não em valor absoluto, porque esse limite muda com a classe da
# máquina (ver ISO_10816_1 abaixo). Assim um motor de 7,5 kW e um de 22 kW
# operam ambos dentro da zona de operação contínua da sua classe.
FRACAO_VIBRACAO_SAUDAVEL = (0.62, 0.12)  # média e desvio, em fração do alerta

# Limites padrão quando o equipamento não traz limites próprios cadastrados.
LIMITES_PADRAO = {
    "temperatura": {"alerta": 55.0, "critico": 70.0},
    "vibracao": {"alerta": 2.8, "critico": 7.1},
}

# Fronteiras de zona da ISO 10816-1 em velocidade RMS (mm/s), por classe de
# máquina. A norma separa as máquinas pela potência: classe I até 15 kW,
# classe II de 15 a 75 kW e classe III acima de 75 kW em base rígida.
#
# O alerta é posto na fronteira B/C, acima da qual a norma considera a máquina
# em operação restrita, e o crítico na C/D, a partir da qual há risco de dano.
# Até a Sprint 3 o alerta era uma constante global de 4,5 mm/s, que é a
# fronteira B/C da classe III: um motor de 7,5 kW só entraria em alerta com
# vibração duas vezes e meia acima do que a norma admite para ele.
ISO_10816_1 = {
    "I":   {"ate_kw": 15.0,    "alerta": 1.8, "critico": 4.5},
    "II":  {"ate_kw": 75.0,    "alerta": 2.8, "critico": 7.1},
    "III": {"ate_kw": float("inf"), "alerta": 4.5, "critico": 11.2},
}


def classe_iso(potencia_kw: float) -> str:
    """Classe da máquina na ISO 10816-1, a partir da potência de placa."""
    for classe, faixa in ISO_10816_1.items():
        if potencia_kw < faixa["ate_kw"]:
            return classe
    return "III"

# Frações da corrente nominal de placa usadas como limite de corrente.
FATOR_CORRENTE = {"alerta": 0.90, "critico": 1.05}


# ───────────────────────────── Limites ──────────────────────────────────

def limites_para(eq: dict) -> dict:
    """
    Resolve os limites operacionais de um equipamento.

    Antes (Sprint 2 e 3) os limites eram constantes globais, iguais para
    qualquer motor: corrente de alerta em 20 A e crítico em 25 A, abaixo dos
    28,5 A nominais do WEG W22 cadastrado. Ou seja, o motor nasceria em estado
    crítico operando na carga de placa.

    Agora os limites de corrente derivam da corrente nominal da própria ficha
    técnica (90% da nominal para alerta, 105% para crítico), os de vibração
    saem da classe da máquina na ISO 10816-1, que depende da potência de placa,
    e o equipamento pode sobrescrever qualquer limite pelo campo `limites` do
    cadastro.
    """
    limites = {k: dict(v) for k, v in LIMITES_PADRAO.items()}

    nominal = float(eq.get("corrente_a") or 0) or 20.0
    limites["corrente"] = {
        "alerta": round(nominal * FATOR_CORRENTE["alerta"], 1),
        "critico": round(nominal * FATOR_CORRENTE["critico"], 1),
    }

    faixa = ISO_10816_1[classe_iso(float(eq.get("potencia_kw") or 0))]
    limites["vibracao"] = {"alerta": faixa["alerta"], "critico": faixa["critico"]}

    for sensor, valores in (eq.get("limites") or {}).items():
        if sensor in limites:
            limites[sensor].update(valores)

    return limites


def _baseline_vibracao(limites: dict) -> tuple[float, float]:
    """Média e desvio da vibração saudável, proporcionais ao limite do ativo."""
    alerta = limites["vibracao"]["alerta"]
    media, desvio = FRACAO_VIBRACAO_SAUDAVEL
    return alerta * media, alerta * desvio


def get_status(valor: float, sensor: str, limites: dict) -> str:
    """Classifica uma leitura em NORMAL / ALERTA / CRÍTICO."""
    lim = limites[sensor]
    if valor >= lim["critico"]:
        return "CRÍTICO"
    if valor >= lim["alerta"]:
        return "ALERTA"
    return "NORMAL"


def get_cor_status(status: str) -> str:
    """Cor semântica do status (verde / amarelo / vermelho)."""
    return CORES_STATUS.get(status, "#3498db")


def status_geral(leitura: dict, limites: dict) -> tuple[str, str]:
    """
    Retorna o pior status entre os sensores e qual sensor o causou.

    Na Sprint 3 a tela de plantas considerava apenas a temperatura, de modo que
    um motor com vibração crítica aparecia como saudável no card. Agora todas as
    telas usam esta mesma função.
    """
    avaliacoes = [(get_status(leitura[s], s, limites), s) for s in SENSORES]
    avaliacoes.sort(key=lambda item: STATUS_ORDEM[item[0]], reverse=True)
    return avaliacoes[0]


# ──────────────────────────── Persistência ──────────────────────────────

def _carregar_tudo() -> dict:
    if not DATA_PATH.exists() or DATA_PATH.stat().st_size == 0:
        return {}
    with open(DATA_PATH, "r", encoding="utf-8") as fp:
        return json.load(fp)


def _salvar_tudo(dados: dict) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as fp:
        json.dump(dados, fp, ensure_ascii=False, indent=2)


def _registro(ts: datetime, leitura: dict) -> dict:
    return {
        "timestamp": ts.isoformat(timespec="seconds"),
        "temperatura": round(leitura["temperatura"], 1),
        "vibracao": round(leitura["vibracao"], 2),
        "corrente": round(leitura["corrente"], 1),
    }


def semear_historico(eq: dict, dias: int = 7, passo_min: int = 10) -> list:
    """
    Cria o histórico inicial de um equipamento, uma única vez, e grava em disco.

    A semente é determinística por TAG, então o histórico de um ativo é sempre o
    mesmo. Na Sprint 3 a série era recriada a cada execução com
    `random.seed(hash(tag) % 9999)`; como o `hash()` de string em Python usa uma
    semente aleatória por processo, os gráficos mudavam a cada restart do app.
    """
    rng = random.Random(f"duo::{eq['tag']}")
    limites = limites_para(eq)
    nominal = float(eq.get("corrente_a") or 0) or 20.0

    total = int(dias * 24 * 60 / passo_min)
    inicio = datetime.now() - timedelta(minutes=passo_min * total)

    temp_med, temp_dp = BASELINE["temperatura"]
    cor_med, cor_dp = BASELINE["corrente"]
    vib_med, vib_dp = _baseline_vibracao(limites)

    serie = []
    for i in range(total + 1):
        ts = inicio + timedelta(minutes=passo_min * i)
        # Degradação progressiva nas últimas 8 horas, para dar ao vídeo de
        # demonstração uma tendência visível de desgaste no gráfico.
        restantes = total - i
        fator = 1.0 + max(0.0, (48 - restantes) / 48) * 0.12 if restantes < 48 else 1.0
        serie.append(
            _registro(
                ts,
                {
                    "temperatura": max(20.0, rng.gauss(temp_med, temp_dp) * fator),
                    "vibracao": max(0.1, rng.gauss(vib_med, vib_dp) * fator),
                    "corrente": max(0.0, rng.gauss(cor_med, cor_dp) * nominal * fator),
                },
            )
        )

    dados = _carregar_tudo()
    dados[eq["tag"]] = serie
    _salvar_tudo(dados)
    return serie


def garantir_historico(equipamentos: list) -> None:
    """Semeia o histórico de todo equipamento que ainda não tem série gravada."""
    dados = _carregar_tudo()
    for eq in equipamentos:
        if not dados.get(eq["tag"]):
            semear_historico(eq)
            dados = _carregar_tudo()


def carregar_serie(tag: str) -> list:
    return _carregar_tudo().get(tag, [])


def historico(eq: dict, dias: int = 7) -> pd.DataFrame:
    """Série temporal persistida do equipamento, recortada pelo período pedido."""
    serie = carregar_serie(eq["tag"])
    if not serie:
        serie = semear_historico(eq)

    df = pd.DataFrame(serie)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    corte = datetime.now() - timedelta(days=dias)
    return df[df["timestamp"] >= corte].reset_index(drop=True)


def leitura_atual(eq: dict) -> dict:
    """
    Última leitura gravada do equipamento, com a idade do dado em segundos.

    A idade alimenta o indicador ONLINE / OFFLINE da interface, que na Sprint 3
    era um selo fixo escrito em HTML e dizia "ONLINE" mesmo com dado velho.
    """
    serie = carregar_serie(eq["tag"]) or semear_historico(eq)
    ultimo = serie[-1]
    ts = datetime.fromisoformat(ultimo["timestamp"])
    return {
        **{s: ultimo[s] for s in SENSORES},
        "timestamp": ts.strftime("%d/%m/%Y %H:%M:%S"),
        "idade_s": max(0, int((datetime.now() - ts).total_seconds())),
    }


# ───────────────────────── Avanço da simulação ──────────────────────────

_rng = random.Random()


def avancar_leitura(eq: dict, forcar_anomalia: Optional[str] = None) -> dict:
    """
    Gera e persiste a próxima leitura do equipamento.

    Este é o único ponto do sistema que cria leitura nova. O movimento é um
    passeio aleatório com reversão à média (a leitura nova parte da anterior, e
    não de um sorteio independente), o que produz séries contínuas em vez dos
    saltos que a Sprint 3 mostrava entre uma atualização e outra do painel.

    `forcar_anomalia` recebe o nome de um sensor e empurra a leitura para a faixa
    de alerta ou crítico. É o que sustenta o botão "Simular anomalia" usado na
    demonstração: na Sprint 3 o parâmetro equivalente existia na assinatura de
    `obter_alertas()` mas nenhuma tela o acionava.
    """
    limites = limites_para(eq)
    nominal = float(eq.get("corrente_a") or 0) or 20.0
    anterior = leitura_atual(eq)

    vib_alvo, vib_dp = _baseline_vibracao(limites)
    alvo = {
        "temperatura": BASELINE["temperatura"][0],
        "vibracao": vib_alvo,
        "corrente": BASELINE["corrente"][0] * nominal,
    }
    passo = {"temperatura": 1.6, "vibracao": vib_dp * 0.85, "corrente": nominal * 0.025}

    nova = {}
    for sensor in SENSORES:
        atual = float(anterior[sensor])
        reversao = (alvo[sensor] - atual) * 0.18
        nova[sensor] = max(0.0, atual + reversao + _rng.gauss(0, passo[sensor]))

    if forcar_anomalia in SENSORES:
        lim = limites[forcar_anomalia]
        nova[forcar_anomalia] = _rng.uniform(lim["alerta"], lim["critico"] * 1.12)

    registro = _registro(datetime.now(), nova)

    dados = _carregar_tudo()
    serie = dados.get(eq["tag"], [])
    serie.append(registro)
    # Mantém no máximo 7 dias de leituras a cada 10 min, para o arquivo não crescer
    # indefinidamente durante as demonstrações.
    dados[eq["tag"]] = serie[-1009:]
    _salvar_tudo(dados)

    return {**registro, "idade_s": 0}


def registrar_leitura_manual(eq: dict, leitura: dict) -> dict:
    """
    Grava uma leitura informada pelo operador (human-in-the-loop).

    Usada na tela de dados brutos: o operador converte o sinal lido no
    equipamento e envia o valor para o histórico, que é o mesmo consumido pelo
    painel e pelo dashboard. Na Sprint 3 a tela de conversão era um cálculo
    isolado, sem efeito no restante do sistema.
    """
    atual = leitura_atual(eq)
    completo = {s: float(leitura.get(s, atual[s])) for s in SENSORES}
    registro = _registro(datetime.now(), completo)

    dados = _carregar_tudo()
    serie = dados.get(eq["tag"], [])
    serie.append(registro)
    dados[eq["tag"]] = serie[-1009:]
    _salvar_tudo(dados)
    return {**registro, "idade_s": 0}
