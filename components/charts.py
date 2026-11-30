"""
Componentes de gráfico
======================
Gráficos de série temporal reutilizáveis, com as faixas de alerta e crítico do
próprio equipamento desenhadas sobre a série.

Na Sprint 3 a função de gráfico vivia dentro de `views/05_dashboard.py` e
construía a cor de preenchimento com `bytes.fromhex` sobre a string hexadecimal,
o que quebrava para qualquer cor em formato diferente. Aqui a conversão é
explícita e o componente pode ser reaproveitado por outras telas.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from services.telemetry_service import ROTULOS, UNIDADES

COR_SENSOR = {"temperatura": "#e74c3c", "vibracao": "#9b59b6", "corrente": "#3498db"}


def _rgba(cor_hex: str, alpha: float) -> str:
    cor_hex = cor_hex.lstrip("#")
    r, g, b = (int(cor_hex[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def grafico_sensor(df: pd.DataFrame, sensor: str, limites: dict, altura: int = 260) -> go.Figure:
    """Série temporal de um sensor com as linhas de alerta e crítico do ativo."""
    cor = COR_SENSOR.get(sensor, "#3498db")
    lim = limites[sensor]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df[sensor],
            mode="lines",
            name=ROTULOS[sensor],
            line=dict(color=cor, width=1.8),
            fill="tozeroy",
            fillcolor=_rgba(cor, 0.12),
            hovertemplate="%{x|%d/%m %H:%M}<br>%{y} " + UNIDADES[sensor] + "<extra></extra>",
        )
    )
    fig.add_hline(
        y=lim["alerta"],
        line_dash="dash",
        line_color="#f39c12",
        line_width=1.5,
        annotation_text=f"⚠ Alerta ({lim['alerta']})",
        annotation_position="top right",
        annotation_font_color="#f39c12",
    )
    fig.add_hline(
        y=lim["critico"],
        line_dash="dash",
        line_color="#e74c3c",
        line_width=1.5,
        annotation_text=f"🔴 Crítico ({lim['critico']})",
        annotation_position="top right",
        annotation_font_color="#e74c3c",
    )
    fig.update_layout(
        title=dict(
            text=f"{ROTULOS[sensor]} ({UNIDADES[sensor]})",
            font=dict(color="white", size=14),
        ),
        height=altura,
        plot_bgcolor="#0e0e1a",
        paper_bgcolor="#0e0e1a",
        font=dict(color="#ccc"),
        xaxis=dict(gridcolor="#222", showgrid=True, title=None),
        yaxis=dict(gridcolor="#222", showgrid=True, title=None),
        margin=dict(t=40, b=20, l=10, r=10),
        showlegend=False,
    )
    return fig
