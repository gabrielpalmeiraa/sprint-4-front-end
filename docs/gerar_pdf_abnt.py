"""
Gera o PDF da documentação final no padrão ABNT (NBR 14724) a partir do
arquivo docs/DOCUMENTACAO_FINAL.md.

O markdown é a fonte única: este script acrescenta os elementos pré-textuais
(capa, folha de rosto, resumo, listas e sumário), numera figuras e quadros na
ordem em que aparecem, monta o sumário com as páginas reais e aplica a
formatação da norma (A4, margens 3/2/2/3 cm, Arial 12, entrelinha 1,5,
texto justificado, recuo de 1,25 cm na primeira linha).

Rodar:
    pip install markdown weasyprint
    python3 docs/gerar_pdf_abnt.py
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import markdown
from weasyprint import HTML

RAIZ = Path(__file__).resolve().parents[1]
ORIGEM = RAIZ / "docs" / "DOCUMENTACAO_FINAL.md"
DESTINO = RAIZ / "docs" / "DUO_Sprint4_Documentacao_Final.pdf"

TITULO = "DUO: Gêmeo Digital para a Linha de Beneficiamento de Café"
SUBTITULO = "Documentação final do projeto · Challenge Sprint 4"
DISCIPLINA = "Front End &amp; Mobile Development"
INSTITUICAO = "Faculdade de Informática e Administração Paulista (FIAP)"
CURSO = "Graduação em Inteligência Artificial"
AUTORES = ["Gabriel Palmeira (RM 563522)", "Mayara Mota (RM 563887)"]
TURMA = "Turma 2TIAPY"
CIDADE = "São Paulo"
ANO = "2026"
REPOSITORIO = "https://github.com/gabrielpalmeiraa/sprint-4-front-end"

SIGLAS = [
    ("ABNT", "Associação Brasileira de Normas Técnicas"),
    ("ADC", "Analog-to-Digital Converter (conversor analógico-digital)"),
    ("API", "Application Programming Interface"),
    ("ARIA", "Accessible Rich Internet Applications"),
    ("CSV", "Comma-Separated Values"),
    ("HTTP", "Hypertext Transfer Protocol"),
    ("ISO", "International Organization for Standardization"),
    ("JSON", "JavaScript Object Notation"),
    ("MQTT", "Message Queuing Telemetry Transport"),
    ("NLP", "Natural Language Processing (processamento de linguagem natural)"),
    ("REST", "Representational State Transfer"),
    ("RMS", "Root Mean Square (valor eficaz)"),
    ("SGBD", "Sistema Gerenciador de Banco de Dados"),
    ("SVG", "Scalable Vector Graphics"),
    ("TAG", "Identificador do ativo no cadastro técnico"),
]


# ───────────────────────── Leitura e recorte do markdown ─────────────────────

def carregar() -> tuple[str, str]:
    """Devolve (resumo em markdown, corpo em markdown)."""
    texto = ORIGEM.read_text(encoding="utf-8")

    inicio_resumo = texto.index("## RESUMO")
    inicio_corpo = texto.index("## 1 INTRODUÇÃO")

    resumo = texto[inicio_resumo:inicio_corpo].replace("## RESUMO", "", 1).strip()
    corpo = texto[inicio_corpo:]
    return resumo, corpo


def para_html(texto_md: str) -> str:
    return markdown.markdown(
        texto_md,
        extensions=["tables", "fenced_code", "codehilite", "sane_lists"],
        extension_configs={
            "codehilite": {"guess_lang": False, "noclasses": True, "pygments_style": "friendly"}
        },
    )


# ──────────────────────── Numeração de figuras e quadros ─────────────────────

FIGURA = re.compile(
    r'<p><img alt="(?P<cap>[^"]*)" src="(?P<src>[^"]*)"\s*/?></p>\s*'
    r'<p><em>(?P<fonte>Fonte:.*?)</em></p>',
    re.DOTALL,
)

QUADRO = re.compile(
    r"<p><strong>Quadro:\s*(?P<cap>(?:(?!</strong>).)*)</strong></p>\s*"
    r"(?P<corpo><table>.*?</table>|<div class=\"codehilite\".*?</div>|<pre.*?</pre>)\s*"
    r"<p><em>(?P<fonte>Fonte:[^<]*)</em></p>",
    re.DOTALL,
)


def numerar(corpo_html: str) -> tuple[str, list[tuple[str, str]], list[tuple[str, str]]]:
    figuras: list[tuple[str, str]] = []
    quadros: list[tuple[str, str]] = []

    def troca_figura(m: re.Match) -> str:
        n = len(figuras) + 1
        ident = f"fig{n}"
        legenda = f"Figura {n} – {m.group('cap')}"
        figuras.append((ident, legenda))
        return (
            f'<figure id="{ident}" class="figura">'
            f'<p class="legenda">{legenda}</p>'
            f'<img src="{m.group("src")}" alt="{m.group("cap")}"/>'
            f'<p class="fonte">{m.group("fonte")}</p>'
            f"</figure>"
        )

    def troca_quadro(m: re.Match) -> str:
        n = len(quadros) + 1
        ident = f"quadro{n}"
        legenda = f"Quadro {n} – {m.group('cap')}"
        quadros.append((ident, legenda))
        return (
            f'<div id="{ident}" class="quadro">'
            f'<p class="legenda">{legenda}</p>'
            f'{m.group("corpo")}'
            f'<p class="fonte">{m.group("fonte")}</p>'
            f"</div>"
        )

    corpo_html = FIGURA.sub(troca_figura, corpo_html)
    corpo_html = QUADRO.sub(troca_quadro, corpo_html)
    return corpo_html, figuras, quadros


# ──────────────────────────────── Sumário ────────────────────────────────────

CABECALHO = re.compile(r"<h(?P<n>[234])>(?P<txt>.*?)</h(?P=n)>", re.DOTALL)
SEM_NUMERO = ("REFERÊNCIAS", "APÊNDICE")


def indexar(corpo_html: str) -> tuple[str, list[tuple[int, str, str]]]:
    itens: list[tuple[int, str, str]] = []

    def troca(m: re.Match) -> str:
        nivel = int(m.group("n")) - 1
        texto = re.sub(r"<.*?>", "", m.group("txt")).strip()
        ident = f"sec{len(itens) + 1}"
        itens.append((nivel, ident, texto))
        classe = "primaria" if nivel == 1 else ""
        if nivel == 1 and texto.upper().startswith(SEM_NUMERO):
            classe += " centralizada"
        return f'<h{m.group("n")} id="{ident}" class="{classe}">{m.group("txt")}</h{m.group("n")}>'

    return CABECALHO.sub(troca, corpo_html), itens


def marcar_referencias(corpo_html: str) -> str:
    """Isola a lista de referências para receber a formatação da NBR 6023:
    alinhada à esquerda, sem recuo, com espaçamento simples entre linhas."""
    inicio = corpo_html.find("REFERÊNCIAS</h2>")
    if inicio == -1:
        return corpo_html
    inicio = corpo_html.index("</h2>", inicio) + len("</h2>")
    fim = corpo_html.find("<h2", inicio)
    fim = len(corpo_html) if fim == -1 else fim
    return (
        corpo_html[:inicio]
        + '<div class="referencias">'
        + corpo_html[inicio:fim]
        + "</div>"
        + corpo_html[fim:]
    )


def lista_sumario(itens: list[tuple[int, str, str]]) -> str:
    linhas = []
    for nivel, ident, texto in itens:
        linhas.append(
            f'<p class="sum n{nivel}"><a href="#{ident}">{html.escape(texto)}</a></p>'
        )
    return "\n".join(linhas)


def lista_ilustracoes(itens: list[tuple[str, str]]) -> str:
    return "\n".join(
        f'<p class="sum ilu"><a href="#{ident}">'
        f'{html.escape(re.sub(r"<.*?>", "", legenda))}</a></p>'
        for ident, legenda in itens
    )


# ──────────────────────────── Elementos pré-textuais ─────────────────────────

def capa() -> str:
    """A capa é gerada em documento separado para não entrar na contagem de
    páginas, como pede a NBR 14724: a contagem começa na folha de rosto."""
    return f"""
<section class="capa">
  <p class="inst">{INSTITUICAO.upper()}<br/>{CURSO.upper()}</p>
  <p class="autores-capa">{"<br/>".join(AUTORES)}</p>
  <div class="titulo-capa">
    <p class="t">{TITULO.upper()}</p>
    <p class="st">{SUBTITULO}</p>
  </div>
  <p class="cidade">{CIDADE.upper()}<br/>{ANO}</p>
</section>
"""


def pretextuais(resumo_html: str, itens, figuras, quadros) -> str:
    autores = "<br/>".join(AUTORES)
    siglas = "\n".join(
        f'<p class="sigla"><span class="s">{s}</span><span class="d">{d}</span></p>'
        for s, d in SIGLAS
    )
    return f"""
<section class="folha">
  <p class="autores-rosto">{autores}</p>
  <div class="titulo-rosto">
    <p class="t">{TITULO.upper()}</p>
    <p class="st">{SUBTITULO}</p>
  </div>
  <div class="nota">
    <p>Documentação final apresentada à disciplina de {DISCIPLINA} do curso de
    Inteligência Artificial da {INSTITUICAO}, como requisito parcial de
    avaliação do Challenge Sprint 4, desenvolvido em parceria com a empresa
    Forzy.</p>
    <p>{TURMA}.</p>
    <p>Orientação: corpo docente da disciplina de {DISCIPLINA}.</p>
    <p>Repositório do projeto: {REPOSITORIO}</p>
  </div>
  <p class="cidade">{CIDADE.upper()}<br/>{ANO}</p>
</section>

<section class="pre">
  <h2 class="pre-titulo">RESUMO</h2>
  <div class="resumo">{resumo_html}</div>
</section>

<section class="pre">
  <h2 class="pre-titulo">LISTA DE FIGURAS</h2>
  {lista_ilustracoes(figuras)}
</section>

<section class="pre">
  <h2 class="pre-titulo">LISTA DE QUADROS</h2>
  {lista_ilustracoes(quadros)}
</section>

<section class="pre">
  <h2 class="pre-titulo">LISTA DE ABREVIATURAS E SIGLAS</h2>
  {siglas}
</section>

<section class="pre">
  <h2 class="pre-titulo">SUMÁRIO</h2>
  {lista_sumario(itens)}
</section>
"""


# ──────────────────────────────────── CSS ────────────────────────────────────

CSS = """
@page {
  size: A4;
  margin: 3cm 2cm 2cm 3cm;
  @top-right { content: counter(page); font-family: Arial, sans-serif; font-size: 10pt; color: #000; }
}
@page capa { margin: 3cm 2cm 2cm 3cm; @top-right { content: none; } }
@page pre   { margin: 3cm 2cm 2cm 3cm; @top-right { content: none; } }

html { font-family: Arial, "Liberation Sans", sans-serif; font-size: 12pt; color: #000;
       hyphens: auto; }
h2, h3, h4, .legenda, .fonte, pre, code, table { hyphens: none; }
body { margin: 0; }

p { margin: 0 0 6pt 0; line-height: 1.5; text-align: justify; text-indent: 1.25cm; }
a { color: #000; text-decoration: none; }
strong { font-weight: bold; }

/* ───── capa e folha de rosto ───── */
.capa { page: capa; height: 24.5cm; display: flex; flex-direction: column;
        justify-content: space-between; }
.folha { page: pre; height: 24.5cm; display: flex; flex-direction: column;
         justify-content: space-between; }
.capa .inst { text-indent: 0; text-align: center; font-weight: bold; line-height: 1.5; }
.autores-capa { text-indent: 0; text-align: center; margin-top: 4.5cm; line-height: 1.5; }
.titulo-capa { margin-top: 4.5cm; }
.titulo-capa .t, .titulo-rosto .t { text-indent: 0; text-align: center; font-weight: bold; font-size: 14pt; line-height: 1.5; }
.titulo-capa .st, .titulo-rosto .st { text-indent: 0; text-align: center; font-size: 12pt; margin-top: 6pt; }
.cidade { text-indent: 0; text-align: center; margin: 0; line-height: 1.5; }

.pre { page: pre; break-before: page; }
.autores-rosto { text-indent: 0; text-align: center; line-height: 1.5; }
.titulo-rosto { margin-top: 4cm; }
.nota { margin-top: 3cm; margin-left: 8cm; }
.nota p { text-indent: 0; font-size: 10pt; line-height: 1.2; text-align: justify; margin-bottom: 8pt; }

.pre-titulo { text-indent: 0; text-align: center; font-weight: bold; font-size: 12pt;
              margin: 0 0 1.5em 0; letter-spacing: .5px; }
.resumo p { text-indent: 0; text-align: justify; }
.resumo p + p { margin-top: 1.5em; }

.sigla { text-indent: 0; margin-bottom: 4pt; line-height: 1.3; }
.sigla .s { display: inline-block; width: 2.6cm; font-weight: bold; }
.sigla .d { display: inline-block; width: 12cm; vertical-align: top; }

/* ───── sumário e listas ───── */
.sum { text-indent: 0; margin: 0 0 7pt 0; line-height: 1.3; text-align: left; }
.sum.n1 { font-weight: bold; text-transform: uppercase; }
.sum.n2 { margin-left: 0.9cm; }
.sum.n3 { margin-left: 1.8cm; }
.sum a::after { content: leader('.') target-counter(attr(href), page); }

/* ───── corpo ───── */
h2, h3, h4 { font-family: Arial, "Liberation Sans", sans-serif; text-align: left; text-indent: 0;
             line-height: 1.5; break-after: avoid; }
h2 { font-size: 12pt; font-weight: bold; text-transform: uppercase; margin: 0 0 1.5em 0;
     break-before: page; bookmark-level: 1; bookmark-label: content(); }
h2.centralizada { text-align: center; }
h3 { font-size: 12pt; font-weight: bold; margin: 1.5em 0 .6em 0; bookmark-level: 2; bookmark-label: content(); }
h4 { font-size: 12pt; font-weight: normal; font-style: italic; margin: 1.3em 0 .5em 0;
     bookmark-level: 3; bookmark-label: content(); }

ul, ol { margin: 0 0 8pt 1.25cm; padding-left: 1cm; }
li { line-height: 1.5; text-align: justify; margin-bottom: 3pt; }

code { font-family: "DejaVu Sans Mono", monospace; font-size: 10pt; }
p code, li code, td code { background: #f0f2f4; padding: 0 2px; overflow-wrap: anywhere; }

pre { font-family: "DejaVu Sans Mono", monospace; font-size: 9pt; line-height: 1.25;
      background: #f6f7f9; border: 1px solid #c9cfd6; padding: 8pt 10pt; margin: 0;
      white-space: pre-wrap; word-break: break-word; text-indent: 0; break-inside: avoid; }
pre code { font-size: 9pt; background: none; }
.codehilite { margin: 0; }

/* ───── figuras e quadros ───── */
.figura, .quadro { margin: 14pt 0 16pt 0; text-align: center; break-inside: avoid; }
.figura img { max-width: 100%; max-height: 10.5cm; border: 1px solid #c9cfd6; }
.legenda { text-indent: 0; text-align: center; font-size: 10pt; line-height: 1.2;
           margin: 0 0 4pt 0; }
.fonte { text-indent: 0; text-align: center; font-size: 10pt; line-height: 1.2;
         margin: 4pt 0 0 0; }

/* NBR 6023: referências alinhadas à esquerda, sem recuo, espaço simples */
.referencias p { text-indent: 0; text-align: left; line-height: 1.0;
                 margin: 0 0 12pt 0; hyphens: none; }

table { border-collapse: collapse; width: 100%; font-size: 10pt; margin: 0 auto; }
th, td { border: 1px solid #000; padding: 3pt 5pt; text-align: left; vertical-align: top;
         line-height: 1.2; }
th { font-weight: bold; background: #eceff2; }

.quadro pre { text-align: left; }
"""


# ──────────────────────────────── Montagem ───────────────────────────────────

def main() -> None:
    resumo_md, corpo_md = carregar()

    corpo = para_html(corpo_md)
    corpo, figuras, quadros = numerar(corpo)
    corpo = marcar_referencias(corpo)
    corpo, itens = indexar(corpo)

    def pagina(conteudo: str) -> str:
        return (
            '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
            f"<title>{html.escape(TITULO)}</title><style>{CSS}</style></head>"
            f"<body>{conteudo}</body></html>"
        )

    miolo = pagina(
        pretextuais(para_html(resumo_md), itens, figuras, quadros)
        + f'<section class="corpo">{corpo}</section>'
    )
    (RAIZ / "docs" / "_abnt.html").write_text(miolo, encoding="utf-8")

    base = str(RAIZ / "docs")
    pdf_capa = HTML(string=pagina(capa()), base_url=base).write_pdf()
    pdf_miolo = HTML(string=miolo, base_url=base).write_pdf()

    juntar(pdf_capa, pdf_miolo, DESTINO)

    print(f"PDF gerado em {DESTINO}")
    print(f"{len(figuras)} figuras, {len(quadros)} quadros, {len(itens)} seções")


def juntar(capa_pdf: bytes, miolo_pdf: bytes, destino: Path) -> None:
    """Concatena capa e miolo preservando os marcadores do miolo."""
    import io

    from pypdf import PdfWriter

    escritor = PdfWriter()
    escritor.append(io.BytesIO(capa_pdf))
    escritor.append(io.BytesIO(miolo_pdf))
    with open(destino, "wb") as saida:
        escritor.write(saida)


if __name__ == "__main__":
    main()
