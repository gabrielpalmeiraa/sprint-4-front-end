"""
Cadastro Técnico de Equipamento
===============================
Mudanças da Sprint 4
--------------------
* Edição de ativo já cadastrado. A função `atualizar_equipamento()` existia desde
  a Sprint 1 e nunca tinha sido ligada a uma tela, então um erro de digitação na
  ficha era permanente.
* Campos de planta e área, que habilitam a navegação por localização.
* Limites operacionais por ativo (opcionais): sem preenchimento, o sistema deriva
  a faixa de corrente da própria corrente nominal de placa.
* Validação de TAG duplicada, que antes era aceita silenciosamente e criava dois
  ativos com a mesma identificação e a mesma série de telemetria.
"""

import streamlit as st

from services import plant_service
from services import telemetry_service as tel
from services.equipment_service import buscar_equipamento, tag_existe
from services.gateway import atualizar_equipamento, cadastrar_equipamento, listar_equipamentos

editar_id = st.session_state.get("editar_id")
em_edicao = buscar_equipamento(editar_id) if editar_id else None

if em_edicao:
    st.header("✏️ Editar Equipamento")
    st.caption(f"Alterando a ficha técnica de **{em_edicao['tag']}**.")
    if st.button("← Cancelar edição e cadastrar novo"):
        st.session_state.pop("editar_id", None)
        st.rerun()
else:
    st.header("➕ Cadastro Técnico de Equipamento")
    st.caption("Preencha a ficha técnica do ativo que será monitorado pelo DUO.")

base = em_edicao or {}
plantas = plant_service.listar_plantas()
planta_atual = base.get("planta") or plant_service.PLANTA_PADRAO
areas_atual = plant_service.listar_areas(planta_atual)

with st.form("form_cadastro", clear_on_submit=not em_edicao):
    st.subheader("Identificação")
    c1, c2 = st.columns(2)
    tag = c1.text_input("TAG de identificação *", value=base.get("tag", ""), placeholder="EQ-001")
    modelo = c2.text_input("Modelo *", value=base.get("modelo", ""), placeholder="WEG W22")
    fabricante = c1.text_input("Fabricante *", value=base.get("fabricante", ""), placeholder="WEG")
    num_serie = c2.text_input("Nº de série", value=base.get("num_serie", ""), placeholder="SN-2024-001")
    ano_fabricacao = c1.number_input(
        "Ano de fabricação",
        min_value=1950,
        max_value=2030,
        value=int(base.get("ano_fabricacao") or 2023),
        step=1,
    )

    st.divider()
    st.subheader("Localização")
    c5, c6 = st.columns(2)
    planta = c5.selectbox(
        "Planta *",
        plantas,
        index=plantas.index(planta_atual) if planta_atual in plantas else 0,
    )
    area_opcoes = plant_service.listar_areas(planta) or areas_atual
    area_base = base.get("area") or plant_service.AREA_PADRAO
    area = c6.selectbox(
        "Área *",
        area_opcoes,
        index=area_opcoes.index(area_base) if area_base in area_opcoes else 0,
    )
    st.caption(
        "A área selecionada define onde o ativo aparece na navegação por planta. "
        "Ao trocar de planta, confirme a área antes de salvar."
    )

    st.divider()
    st.subheader("Dados elétricos e mecânicos")
    c3, c4 = st.columns(2)
    potencia_kw = c3.number_input(
        "Potência (kW) *",
        min_value=0.0,
        step=0.1,
        format="%.2f",
        value=float(base.get("potencia_kw") or 0.0),
    )
    tensoes = [127, 220, 380, 440, 690]
    tensao_atual = int(base.get("tensao_v") or 380)
    tensao_v = c4.selectbox(
        "Tensão (V) *",
        tensoes,
        index=tensoes.index(tensao_atual) if tensao_atual in tensoes else 2,
    )
    corrente_a = c3.number_input(
        "Corrente nominal (A) *",
        min_value=0.0,
        step=0.1,
        format="%.2f",
        value=float(base.get("corrente_a") or 0.0),
        help="Usada para derivar os limites de corrente do ativo (90% alerta, 105% crítico).",
    )
    rotacao_rpm = c4.number_input(
        "Rotação nominal (RPM)",
        min_value=0,
        step=10,
        value=int(base.get("rotacao_rpm") or 1800),
    )
    fator_potencia = c3.slider(
        "Fator de potência (cos φ)",
        0.0,
        1.0,
        float(base.get("fator_potencia") or 0.92),
        step=0.01,
    )

    with st.expander("⚙️ Limites operacionais personalizados (opcional)"):
        st.caption(
            "Em branco, o DUO aplica os padrões do projeto: temperatura 55/70 °C, "
            "vibração 4,5/7,1 mm/s pela ISO 10816-1 classe II e corrente derivada da nominal."
        )
        limites_base = base.get("limites") or {}
        lc1, lc2 = st.columns(2)
        temp_alerta = lc1.number_input(
            "Temperatura · alerta (°C)",
            min_value=0.0,
            value=float(limites_base.get("temperatura", {}).get("alerta") or 0.0),
            step=1.0,
        )
        temp_critico = lc2.number_input(
            "Temperatura · crítico (°C)",
            min_value=0.0,
            value=float(limites_base.get("temperatura", {}).get("critico") or 0.0),
            step=1.0,
        )
        vib_alerta = lc1.number_input(
            "Vibração · alerta (mm/s)",
            min_value=0.0,
            value=float(limites_base.get("vibracao", {}).get("alerta") or 0.0),
            step=0.1,
        )
        vib_critico = lc2.number_input(
            "Vibração · crítico (mm/s)",
            min_value=0.0,
            value=float(limites_base.get("vibracao", {}).get("critico") or 0.0),
            step=0.1,
        )

    st.divider()
    observacoes = st.text_area(
        "Observações",
        value=base.get("observacoes", ""),
        placeholder="Função do ativo na linha, histórico de manutenção, particularidades.",
    )

    rotulo = "💾 Salvar alterações" if em_edicao else "💾 Cadastrar equipamento"
    enviado = st.form_submit_button(rotulo, type="primary", use_container_width=True)

if enviado:
    erros = []
    if not tag.strip():
        erros.append("TAG de identificação é obrigatória.")
    elif tag_existe(tag, ignorar_id=em_edicao["id"] if em_edicao else None):
        erros.append(f"Já existe um ativo com a TAG {tag.strip().upper()}.")
    if not modelo.strip():
        erros.append("Modelo é obrigatório.")
    if not fabricante.strip():
        erros.append("Fabricante é obrigatório.")
    if potencia_kw <= 0:
        erros.append("Potência deve ser maior que zero.")
    if corrente_a <= 0:
        erros.append("Corrente nominal deve ser maior que zero, pois define os limites de corrente.")
    if temp_alerta and temp_critico and temp_critico <= temp_alerta:
        erros.append("O limite crítico de temperatura deve ser maior que o de alerta.")
    if vib_alerta and vib_critico and vib_critico <= vib_alerta:
        erros.append("O limite crítico de vibração deve ser maior que o de alerta.")

    if erros:
        for erro in erros:
            st.error(erro)
    else:
        limites = {}
        if temp_alerta and temp_critico:
            limites["temperatura"] = {"alerta": temp_alerta, "critico": temp_critico}
        if vib_alerta and vib_critico:
            limites["vibracao"] = {"alerta": vib_alerta, "critico": vib_critico}

        dados = {
            "tag": tag.strip().upper(),
            "modelo": modelo.strip(),
            "fabricante": fabricante.strip(),
            "num_serie": num_serie.strip(),
            "ano_fabricacao": int(ano_fabricacao),
            "planta": planta,
            "area": area,
            "potencia_kw": potencia_kw,
            "tensao_v": tensao_v,
            "corrente_a": corrente_a,
            "rotacao_rpm": int(rotacao_rpm),
            "fator_potencia": fator_potencia,
            "limites": limites,
            "observacoes": observacoes.strip(),
        }

        if em_edicao:
            eq = atualizar_equipamento(em_edicao["id"], em_edicao["tag"], dados)
            st.session_state.pop("editar_id", None)
            st.success(f"✅ Ficha de **{eq['tag']}** atualizada.")
        else:
            eq = cadastrar_equipamento(dados)
            tel.garantir_historico(listar_equipamentos())
            st.success(f"✅ Equipamento **{eq['tag']}** cadastrado e já monitorado pelo painel.")
            st.balloons()

        lim = tel.limites_para(eq)
        st.caption(
            f"Limites aplicados · corrente: alerta {lim['corrente']['alerta']} A, "
            f"crítico {lim['corrente']['critico']} A · "
            f"temperatura: {lim['temperatura']['alerta']}/{lim['temperatura']['critico']} °C · "
            f"vibração: {lim['vibracao']['alerta']}/{lim['vibracao']['critico']} mm/s."
        )
