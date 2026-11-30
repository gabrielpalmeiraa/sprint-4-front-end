"""
Placa de identificação do motor
===============================
Desenha, em SVG, a placa de dados do ativo a partir da própria ficha técnica
cadastrada.

Mudanças da Sprint 4
--------------------
Na Sprint 3 a "placa extraída por visão computacional" era uma imagem
hospedada em um site de catálogo de terceiros, carregada por URL. Isso trazia
três problemas: a aplicação quebrava sem internet, a imagem não tinha relação
com o ativo cadastrado, e a legenda afirmava uma extração por visão
computacional que não existia no projeto.

Agora a placa é renderizada localmente com os dados reais do cadastro e a
interface rotula explicitamente a origem de cada campo. O contrato de
`campos_extraidos` já está no formato que o módulo de visão computacional
deverá devolver (valor mais confiança por campo), então ligar o OCR real é
trocar a origem dos dados, não redesenhar a tela.
"""

from __future__ import annotations

import html


def campos_extraidos(eq: dict) -> list:
    """
    Campos da placa no formato previsto para o retorno do OCR/visão computacional.

    `confianca` é None enquanto a origem é o cadastro manual. Quando o módulo de
    visão computacional estiver ligado, o mesmo dicionário passa a trazer o grau
    de confiança de cada campo lido da foto, e a interface já sabe exibir.
    """
    return [
        {"campo": "TAG", "valor": eq.get("tag", "-"), "confianca": None},
        {"campo": "Modelo", "valor": eq.get("modelo", "-"), "confianca": None},
        {"campo": "Fabricante", "valor": eq.get("fabricante", "-"), "confianca": None},
        {"campo": "Potência", "valor": f"{eq.get('potencia_kw', '-')} kW", "confianca": None},
        {"campo": "Tensão", "valor": f"{eq.get('tensao_v', '-')} V", "confianca": None},
        {"campo": "Corrente nominal", "valor": f"{eq.get('corrente_a', '-')} A", "confianca": None},
        {"campo": "Rotação nominal", "valor": f"{eq.get('rotacao_rpm', '-')} RPM", "confianca": None},
        {"campo": "Fator de potência", "valor": str(eq.get("fator_potencia", "-")), "confianca": None},
        {"campo": "Nº de série", "valor": eq.get("num_serie") or "-", "confianca": None},
        {"campo": "Ano", "valor": str(eq.get("ano_fabricacao") or "-"), "confianca": None},
    ]


def _linha(x: int, y: int, rotulo: str, valor: str) -> str:
    return (
        f'<text x="{x}" y="{y}" fill="#9fb4c7" font-size="11" font-family="monospace">'
        f"{html.escape(rotulo)}</text>"
        f'<text x="{x + 104}" y="{y}" fill="#ffffff" font-size="12" font-family="monospace"'
        f' font-weight="bold">{html.escape(valor)}</text>'
    )


def placa_svg(eq: dict) -> str:
    """SVG da placa de dados, no estilo de uma plaqueta metálica de motor."""
    fabricante = html.escape(str(eq.get("fabricante", "-")))
    modelo = html.escape(str(eq.get("modelo", "-")))

    esquerda = [
        ("POTENCIA", f"{eq.get('potencia_kw', '-')} kW"),
        ("TENSAO", f"{eq.get('tensao_v', '-')} V"),
        ("CORRENTE", f"{eq.get('corrente_a', '-')} A"),
        ("ROTACAO", f"{eq.get('rotacao_rpm', '-')} rpm"),
    ]
    direita = [
        ("COS PHI", str(eq.get("fator_potencia", "-"))),
        ("Nº SERIE", str(eq.get("num_serie") or "-")),
        ("ANO", str(eq.get("ano_fabricacao") or "-")),
        ("TAG", str(eq.get("tag", "-"))),
    ]

    linhas = "".join(_linha(26, 118 + i * 26, r, v) for i, (r, v) in enumerate(esquerda))
    linhas += "".join(_linha(250, 118 + i * 26, r, v) for i, (r, v) in enumerate(direita))

    return f"""
<svg viewBox="0 0 470 250" xmlns="http://www.w3.org/2000/svg" role="img"
     aria-label="Placa de dados do motor {modelo}">
  <rect x="6" y="6" width="458" height="238" rx="10" fill="#1b2430" stroke="#4a6076" stroke-width="3"/>
  <rect x="18" y="18" width="434" height="214" rx="6" fill="none" stroke="#2f3f4f" stroke-width="1.5"/>
  <circle cx="34" cy="34" r="4" fill="#4a6076"/>
  <circle cx="436" cy="34" r="4" fill="#4a6076"/>
  <circle cx="34" cy="216" r="4" fill="#4a6076"/>
  <circle cx="436" cy="216" r="4" fill="#4a6076"/>
  <text x="26" y="58" fill="#ffffff" font-size="22" font-family="monospace" font-weight="bold">
    {fabricante}
  </text>
  <text x="26" y="78" fill="#8fa6bb" font-size="13" font-family="monospace">
    MOTOR TRIFASICO · {modelo}
  </text>
  <line x1="26" y1="90" x2="444" y2="90" stroke="#2f3f4f" stroke-width="1.5"/>
  {linhas}
  <text x="26" y="228" fill="#64788c" font-size="9.5" font-family="monospace">
    IMAGEM SIMULADA · GERADA A PARTIR DO CADASTRO TECNICO
  </text>
</svg>
""".strip()
