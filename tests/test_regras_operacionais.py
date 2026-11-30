"""
Testes das regras que sustentam o painel: limites por ativo, status geral,
persistência da telemetria e registro de eventos.

Rodar:
    python3 -m pytest -q
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import telemetry_service as tel  # noqa: E402
from services.alert_service import avaliar_equipamento, gerar_recomendacao  # noqa: E402
from services.data_converter import (  # noqa: E402
    SENSORES_CORRENTE,
    divisor_recomendado,
    faixa_mensuravel,
    raw_to_amperes,
)
from services.equipment_service import listar_equipamentos  # noqa: E402
from services.plant_service import filtrar  # noqa: E402

MOTOR = {
    "tag": "EQ-TESTE",
    "modelo": "WEG W22",
    "fabricante": "WEG",
    "corrente_a": 28.5,
    "potencia_kw": 15.0,
}


def test_limite_de_corrente_segue_a_corrente_nominal():
    limites = tel.limites_para(MOTOR)
    assert limites["corrente"]["alerta"] == 25.7
    assert limites["corrente"]["critico"] == 29.9
    # A regra da Sprint 3 (20 A de alerta) marcaria o motor como ALERTA operando
    # em carga nominal de placa, o que era o defeito corrigido na Sprint 4.
    assert tel.get_status(28.0, "corrente", limites) == "ALERTA"
    assert tel.get_status(20.0, "corrente", limites) == "NORMAL"


def test_limite_de_vibracao_segue_a_classe_da_maquina_na_iso_10816_1():
    # A norma separa as máquinas por potência, e as fronteiras de zona mudam
    # com a classe. Até a Sprint 3 o alerta era uma constante de 4,5 mm/s, que
    # é a fronteira B/C da classe III, de máquinas acima de 75 kW.
    pequeno = tel.limites_para({**MOTOR, "potencia_kw": 7.5})
    medio = tel.limites_para({**MOTOR, "potencia_kw": 22.0})
    grande = tel.limites_para({**MOTOR, "potencia_kw": 110.0})

    assert tel.classe_iso(7.5) == "I"
    assert (pequeno["vibracao"]["alerta"], pequeno["vibracao"]["critico"]) == (1.8, 4.5)
    assert (medio["vibracao"]["alerta"], medio["vibracao"]["critico"]) == (2.8, 7.1)
    assert (grande["vibracao"]["alerta"], grande["vibracao"]["critico"]) == (4.5, 11.2)

    # 3,0 mm/s é operação contínua para o motor de 22 kW e operação restrita
    # para o de 7,5 kW. A constante global da Sprint 3 chamaria os dois de
    # NORMAL.
    assert tel.get_status(3.0, "vibracao", medio) == "ALERTA"
    assert tel.get_status(3.0, "vibracao", pequeno) == "ALERTA"
    assert tel.get_status(2.0, "vibracao", medio) == "NORMAL"
    assert tel.get_status(2.0, "vibracao", pequeno) == "ALERTA"


def test_simulacao_mantem_o_ativo_saudavel_na_sua_classe():
    # A faixa saudável é relativa ao limite do ativo: motores de classes
    # diferentes nascem ambos em operação contínua, e não um deles já em alerta.
    for potencia in (7.5, 22.0):
        eq = {**MOTOR, "tag": f"EQ-SIM-{potencia}", "potencia_kw": potencia}
        limites = tel.limites_para(eq)
        serie = tel.semear_historico(eq, dias=1)
        acima = [r for r in serie if r["vibracao"] >= limites["vibracao"]["alerta"]]
        assert len(acima) / len(serie) < 0.10


def test_limite_personalizado_do_ativo_prevalece():
    motor = {**MOTOR, "limites": {"temperatura": {"alerta": 50.0, "critico": 65.0}}}
    limites = tel.limites_para(motor)
    assert limites["temperatura"] == {"alerta": 50.0, "critico": 65.0}


def test_status_geral_considera_o_pior_sensor():
    limites = tel.limites_para(MOTOR)
    leitura = {"temperatura": 40.0, "vibracao": 8.0, "corrente": 15.0}
    status, sensor = tel.status_geral(leitura, limites)
    # Na Sprint 3 a tela de plantas olhava só a temperatura e mostraria NORMAL aqui.
    assert (status, sensor) == ("CRÍTICO", "vibracao")


def test_historico_e_deterministico_entre_execucoes():
    serie_1 = tel.semear_historico(MOTOR, dias=1)
    serie_2 = tel.semear_historico(MOTOR, dias=1)
    assert [r["temperatura"] for r in serie_1] == [r["temperatura"] for r in serie_2]


def test_leitura_avancada_fica_persistida():
    tel.semear_historico(MOTOR, dias=1)
    antes = len(tel.carregar_serie(MOTOR["tag"]))
    tel.avancar_leitura(MOTOR)
    assert len(tel.carregar_serie(MOTOR["tag"])) == antes + 1


def test_anomalia_forcada_entra_na_faixa_de_desvio():
    tel.semear_historico(MOTOR, dias=1)
    leitura = tel.avancar_leitura(MOTOR, forcar_anomalia="temperatura")
    limites = tel.limites_para(MOTOR)
    assert leitura["temperatura"] >= limites["temperatura"]["alerta"]


def test_painel_e_dashboard_leem_a_mesma_leitura():
    """
    Garantia da correção central da Sprint 4: as duas telas consultam a mesma
    fonte, então não podem divergir sobre o estado do ativo.
    """
    tel.semear_historico(MOTOR, dias=1)
    tel.avancar_leitura(MOTOR, forcar_anomalia="vibracao")
    alerta = avaliar_equipamento(MOTOR)
    ultima = tel.leitura_atual(MOTOR)
    assert alerta["leitura"]["vibracao"] == ultima["vibracao"]
    assert alerta["status"] in ("ALERTA", "CRÍTICO")


def test_recomendacao_muda_com_a_severidade():
    assert gerar_recomendacao("CRÍTICO", "vibracao")["prioridade"] == "alta"
    assert gerar_recomendacao("ALERTA", "vibracao")["prioridade"] == "media"
    assert gerar_recomendacao("NORMAL", "vibracao")["prioridade"] == "baixa"


def test_filtro_por_planta_e_area_e_real():
    equipamentos = listar_equipamentos()
    norte = filtrar(equipamentos, planta="Planta Norte · MG")
    # Na Sprint 3 a tela devolvia a frota inteira em qualquer área selecionada.
    assert norte and len(norte) < len(equipamentos)
    triagem = filtrar(equipamentos, planta="Planta Norte · MG", area="Área de Triagem")
    assert {eq["tag"] for eq in triagem} == {"EQ-003"}


def test_conversao_de_corrente_respeita_o_sensor_instalado():
    leitura_adc = 3000
    de_5a = raw_to_amperes(leitura_adc, SENSORES_CORRENTE["ACS712-05B (±5 A)"])
    de_30a = raw_to_amperes(leitura_adc, SENSORES_CORRENTE["ACS712-30A (±30 A)"])
    assert de_5a != de_30a


def test_sensor_de_5a_nao_cobre_o_motor_de_28_ampere():
    """
    O ACS712-05B que estava fixo no código da Sprint 1 satura em 5 A, então não
    alcança os 28,5 A nominais do motor monitorado. O de 30 A alcança.
    """
    alcance_5a = faixa_mensuravel(SENSORES_CORRENTE["ACS712-05B (±5 A)"])
    alcance_30a = faixa_mensuravel(SENSORES_CORRENTE["ACS712-30A (±30 A)"])
    assert alcance_5a < 28.5
    assert alcance_30a >= 28.5


def test_divisor_recomendado_cobre_a_corrente_nominal_com_margem():
    sensibilidade = SENSORES_CORRENTE["ACS712-30A (±30 A)"]
    ganho = divisor_recomendado(28.5, sensibilidade)
    assert 0.1 < ganho <= 1.0
    assert faixa_mensuravel(sensibilidade, divisor=ganho) >= 28.5
