"""
Testes de fumaça das telas Streamlit
====================================
Usam `streamlit.testing.v1.AppTest`, que executa o script da página no mesmo
processo e expõe os elementos renderizados. O objetivo é garantir que nenhuma
página quebra ao abrir e que os elementos centrais de cada requisito das sprints
anteriores continuam presentes.

Rodar:
    python3 -m pytest -q
"""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parents[1]

TEMPO_LIMITE = 60

PAGINAS = [
    "views/00_painel_alertas.py",
    "views/01_consulta.py",
    "views/02_cadastro.py",
    "views/03_dados_brutos.py",
    "views/04_plantas.py",
    "views/05_dashboard.py",
]


def _abrir(caminho: str) -> AppTest:
    app = AppTest.from_file(str(RAIZ / caminho), default_timeout=TEMPO_LIMITE)
    app.run()
    return app


@pytest.mark.parametrize("caminho", PAGINAS)
def test_pagina_abre_sem_excecao(caminho):
    app = _abrir(caminho)
    assert not app.exception, f"{caminho} levantou exceção: {app.exception}"


def test_entrada_da_aplicacao_e_o_painel_de_alertas():
    app = _abrir("app.py")
    assert not app.exception


def test_painel_mostra_contadores_e_historico():
    app = _abrir("views/00_painel_alertas.py")
    titulos = [m.label for m in app.metric]
    assert any("Críticos" in t for t in titulos)
    assert any("atenção" in t.lower() for t in titulos)
    assert any("Histórico de eventos" in s.value for s in app.subheader)


def test_painel_permite_simular_anomalia_e_registra_evento():
    """
    Cobre a jornada da demonstração: injetar o desvio e ver a transição de estado
    aparecer como notificação e no histórico.
    """
    # Parte de um estado conhecido: sem isto o ativo pode já estar em alerta
    # quando o teste roda depois de outros, e a injeção não produziria
    # transição nenhuma para a tela notificar.
    from services import telemetry_service as tel
    from services.equipment_service import listar_equipamentos

    eq = next(e for e in listar_equipamentos() if e["tag"] == "EQ-001")
    limites = tel.limites_para(eq)
    tel.registrar_leitura_manual(
        eq,
        {
            "temperatura": limites["temperatura"]["alerta"] * 0.7,
            "vibracao": limites["vibracao"]["alerta"] * 0.5,
            "corrente": limites["corrente"]["alerta"] * 0.6,
        },
    )
    assert tel.status_geral(tel.leitura_atual(eq), limites)[0] == "NORMAL"

    app = _abrir("views/00_painel_alertas.py")

    seletor = next(s for s in app.selectbox if s.label == "Simular anomalia em")
    seletor.select("EQ-001").run()

    botao = next(b for b in app.button if "Injetar desvio" in b.label)
    botao.click().run()

    assert not app.exception
    alarmes = [e.value for e in app.error] + [w.value for w in app.warning]
    assert any("EQ-001" in texto for texto in alarmes), alarmes


def test_dashboard_tem_graficos_limites_e_exportacao():
    app = _abrir("views/05_dashboard.py")
    assert not app.exception
    # Um gráfico por sensor monitorado.
    assert len(app.get("plotly_chart")) == 3
    assert app.get("download_button")


def test_navegacao_por_planta_filtra_a_area_selecionada():
    app = _abrir("views/04_plantas.py")
    planta = next(s for s in app.selectbox if s.label == "Planta")
    planta.select("Planta Norte · MG").run()
    area = next(s for s in app.selectbox if s.label == "Área")
    area.select("Área de Triagem").run()

    assert not app.exception
    # A área de triagem tem um único ativo cadastrado (EQ-003).
    atalhos = [b for b in app.button if "Ver Dashboard" in b.label]
    assert len(atalhos) == 1


def test_cadastro_recusa_tag_duplicada():
    app = _abrir("views/02_cadastro.py")
    campos = {t.label: t for t in app.text_input}
    campos["TAG de identificação *"].set_value("EQ-001")
    campos["Modelo *"].set_value("WEG W22")
    campos["Fabricante *"].set_value("WEG")
    numeros = {n.label: n for n in app.number_input}
    numeros["Potência (kW) *"].set_value(15.0)
    numeros["Corrente nominal (A) *"].set_value(28.5)

    botao = next(b for b in app.button if "Cadastrar equipamento" in b.label)
    botao.click().run()

    assert any("EQ-001" in e.value for e in app.error), [e.value for e in app.error]


def test_cadastro_aceita_ativo_novo_e_passa_a_monitorar():
    app = _abrir("views/02_cadastro.py")
    campos = {t.label: t for t in app.text_input}
    campos["TAG de identificação *"].set_value("EQ-900")
    campos["Modelo *"].set_value("WEG W22")
    campos["Fabricante *"].set_value("WEG")
    numeros = {n.label: n for n in app.number_input}
    numeros["Potência (kW) *"].set_value(18.5)
    numeros["Corrente nominal (A) *"].set_value(33.0)

    next(b for b in app.button if "Cadastrar equipamento" in b.label).click().run()

    assert not app.exception
    assert any("EQ-900" in s.value for s in app.success), [s.value for s in app.success]


def test_dados_brutos_avisa_sensor_incompativel_com_o_ativo():
    """
    Verificação de hardware exposta na interface: o ACS712 de 5 A não cobre os
    28,5 A nominais do EQ-001, e a tela precisa dizer isso ao operador.
    """
    app = _abrir("views/03_dados_brutos.py")
    sensor = next(s for s in app.selectbox if s.label == "Sensor de corrente instalado")
    sensor.select("ACS712-05B (±5 A)").run()

    assert not app.exception
    assert any("abaixo dos" in e.value for e in app.error), [e.value for e in app.error]
