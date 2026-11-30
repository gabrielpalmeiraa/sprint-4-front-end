"""
Visualização e conversão de dados brutos
========================================
Mudanças da Sprint 4
--------------------
* A conversão deixou de ser um cálculo isolado: o operador pode enviar a leitura
  convertida para o histórico do ativo, que é a mesma série consumida pelo painel
  e pelo dashboard. É o ponto de human-in-the-loop da solução, útil quando a
  telemetria automática está fora do ar e a leitura é feita em campo.
* O modelo do sensor de corrente é selecionável, porque a sensibilidade fixa de
  0,185 V/A da Sprint 3 corresponde a um sensor de 5 A, abaixo da corrente
  nominal do motor monitorado.
* As últimas leituras persistidas aparecem na tela, dando rastreabilidade ao que
  foi registrado e por qual origem.
"""

import pandas as pd
import streamlit as st

from services import telemetry_service as tel
from services.data_converter import (
    DIVISOR_PADRAO,
    SENSORES_CORRENTE,
    divisor_recomendado,
    faixa_mensuravel,
    raw_to_amperes,
    raw_to_rpm,
    raw_to_temperature,
    raw_to_volts,
)
from services.gateway import listar_equipamentos
from services.telemetry_service import ROTULOS, SENSORES, UNIDADES

st.header("📊 Dados Brutos e Conversão de Sinais")
st.caption("Converta a contagem do ADC em unidades de engenharia e registre a leitura no histórico.")

equipamentos = listar_equipamentos()
if not equipamentos:
    st.warning("Nenhum equipamento cadastrado. Cadastre um primeiro.")
    st.stop()

tel.garantir_historico(equipamentos)

opcoes = {f"{eq['tag']} · {eq['modelo']}": eq for eq in equipamentos}
selecionado = st.selectbox("Equipamento:", list(opcoes.keys()))
eq = opcoes[selecionado]
limites = tel.limites_para(eq)

st.divider()
aba_conv, aba_envio, aba_hist = st.tabs(
    ["🔢 Conversor de sinal", "📥 Registrar leitura", "🗂️ Últimas leituras"]
)

with aba_conv:
    st.subheader("Conversão de sinal bruto")

    c1, c2, c3 = st.columns(3)
    vref = c1.selectbox("Referência do ADC (V)", [3.3, 5.0], index=0)
    bits = c2.selectbox("Resolução do ADC (bits)", [10, 12], index=1)
    maximo = float(2**bits - 1)
    raw = c3.number_input(
        "Valor bruto (contagem do ADC)",
        min_value=0.0,
        max_value=maximo,
        value=min(2966.0, maximo),
        step=1.0,
    )

    c4, c5 = st.columns(2)
    modelo_sensor = c4.selectbox(
        "Sensor de corrente instalado", list(SENSORES_CORRENTE.keys()), index=2
    )
    sensibilidade = SENSORES_CORRENTE[modelo_sensor]
    divisor = c5.number_input(
        "Ganho do divisor resistivo",
        min_value=0.1,
        max_value=1.0,
        value=DIVISOR_PADRAO,
        step=0.01,
        help=(
            "O ACS712 é alimentado em 5 V e entrega 2,5 V com corrente zero, acima do fim "
            "de escala do ADC do ESP32. O divisor traz esse sinal para a faixa legível."
        ),
    )

    # Verificação de compatibilidade entre a montagem escolhida e o ativo.
    alcance = faixa_mensuravel(sensibilidade, vref, bits, divisor=divisor)
    nominal = float(eq.get("corrente_a") or 0)
    if nominal and alcance < nominal:
        sugerido = divisor_recomendado(nominal, sensibilidade, vref)
        st.error(
            f"Esta montagem lê no máximo {alcance} A, abaixo dos {nominal} A nominais de "
            f"{eq['tag']}. Para cobrir o ativo com margem de partida, use divisor de "
            f"aproximadamente {sugerido} ou um sensor de faixa maior."
        )
    elif nominal:
        st.success(f"Montagem compatível: lê até {alcance} A, contra {nominal} A nominais do ativo.")

    # Cada canal do ADC está ligado a um sensor, então a contagem bruta só tem
    # uma leitura válida por vez: a do canal que a produziu. Até a Sprint 3 a
    # tela convertia o mesmo número em corrente, temperatura e rotação ao mesmo
    # tempo, o que exibia combinações fisicamente impossíveis (1,65 V valendo
    # 0 A, 165 °C e 122.880 RPM na mesma linha).
    canal = st.radio(
        "Canal que produziu esta contagem",
        ["Corrente (ACS712)", "Temperatura (LM35)", "Rotação (encoder)"],
        horizontal=True,
    )

    m1, m2 = st.columns(2)
    m1.metric("Tensão no pino", f"{raw_to_volts(raw, vref, bits)} V")
    if canal.startswith("Corrente"):
        m2.metric(
            "Corrente",
            f"{raw_to_amperes(raw, sensibilidade, vref, bits, divisor=divisor):.2f} A",
            help="Desfaz o divisor, subtrai o offset de corrente zero e divide pela sensibilidade.",
        )
    elif canal.startswith("Temperatura"):
        m2.metric(
            "Temperatura",
            f"{raw_to_temperature(raw, vref, bits)} °C",
            help="Sensor linear de 10 mV/°C ligado direto ao pino.",
        )
    else:
        m2.metric(
            "Rotação",
            f"{raw_to_rpm(int(raw))} RPM",
            help="Contagem de pulsos por segundo do encoder, convertida para rotações por minuto.",
        )

    with st.expander("ℹ️ Como a conversão é feita"):
        st.markdown(
            f"""
            | Parâmetro | Valor |
            |---|---|
            | Contagem do ADC | `{raw:.0f}` de `{maximo:.0f}` |
            | Referência (Vref) | {vref} V |
            | Resolução | {bits} bits |
            | Tensão no pino | `raw × Vref / (2^bits - 1)` = {raw_to_volts(raw, vref, bits)} V |
            | Sensor de corrente | {modelo_sensor}, {sensibilidade} V/A |
            | Ganho do divisor | {divisor} |
            | Tensão na saída do sensor | `V_pino / ganho` = {raw_to_volts(raw, vref, bits) / divisor:.3f} V |
            | Offset de corrente zero | Vcc_sensor / 2 = 2,50 V |
            | Corrente | `(V_sensor - offset) / sensibilidade` = {raw_to_amperes(raw, sensibilidade, vref, bits, divisor=divisor)} A |
            | Fim de escala desta montagem | {alcance} A |
            | Temperatura | sensor linear de 10 mV/°C |
            """
        )

with aba_envio:
    st.subheader(f"Registrar leitura de campo · {eq['tag']}")
    st.caption(
        "A leitura entra no mesmo histórico consumido pelo Painel de Alertas e pelo Dashboard, "
        "e passa pelas mesmas faixas de alerta deste ativo."
    )

    atual = tel.leitura_atual(eq)
    with st.form("form_leitura"):
        colunas = st.columns(3)
        valores = {}
        for col, sensor in zip(colunas, SENSORES):
            valores[sensor] = col.number_input(
                f"{ROTULOS[sensor]} ({UNIDADES[sensor]})",
                min_value=0.0,
                value=float(atual[sensor]),
                step=0.1,
            )
        enviar = st.form_submit_button("📥 Registrar no histórico", type="primary", use_container_width=True)

    if enviar:
        tel.registrar_leitura_manual(eq, valores)
        status, sensor = tel.status_geral(valores, limites)
        st.success(f"Leitura registrada. Estado resultante do ativo: **{status}**.")
        if status != "NORMAL":
            st.warning(
                f"O parâmetro de {ROTULOS[sensor].lower()} foi o responsável pelo estado. "
                "O Painel de Alertas já reflete essa mudança."
            )

with aba_hist:
    st.subheader(f"Últimas leituras persistidas · {eq['tag']}")
    serie = tel.carregar_serie(eq["tag"])[-30:][::-1]
    if not serie:
        st.caption("Sem leituras registradas.")
    else:
        df = pd.DataFrame(serie)
        df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.strftime("%d/%m/%Y %H:%M:%S")
        df["estado"] = [
            tel.status_geral({s: r[s] for s in SENSORES}, limites)[0] for r in serie
        ]
        df.columns = ["Data e hora", "Temperatura (°C)", "Vibração (mm/s)", "Corrente (A)", "Estado"]
        st.dataframe(df, use_container_width=True, hide_index=True)
