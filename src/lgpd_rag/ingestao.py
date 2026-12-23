"""Lê o HTML oficial da LGPD (Planalto) e devolve os artigos já estruturados.

A lei tem uma hierarquia própria: artigo > caput ou parágrafo > inciso > alínea.
Preservar essa hierarquia aqui é o que permite, mais tarde, citar "art. 7º, § 5º"
em vez de "trecho 42".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup

FONTE = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm"
HTML_PADRAO = Path(__file__).resolve().parents[2] / "data" / "raw" / "lei-13709.htm"

# O "\d\s?\d*" aceita o erro de digitação da fonte: "Art. 5 7. (VETADO)".
RE_ARTIGO = re.compile(r"^Art\.\s*(\d\s?\d*)\s*[º°]?(-[A-Z])?\.?\s+(.*)$")
RE_PARAGRAFO = re.compile(r"^(§\s*\d+(?:-[A-Z])?\s*[º°]?(?:-[A-Z])?|Parágrafo único)\.?\s+(.*)$")
RE_ITEM = re.compile(r"^([IVXLC]+(?:-[A-Z])?\s*[-–]|[a-z]\))\s+")
RE_CAPITULO = re.compile(r"^CAPÍTULO\s+[IVXLC]+\b")
RE_SECAO = re.compile(r"^Seção\s+[IVXLC]+\b")
RE_FIM = re.compile(r"^Brasília\s*,")

# Anotações do Planalto sobre o histórico da redação. Não são texto da lei.
RE_NOTA = re.compile(r"\s*\((?:Redação dada|Incluíd[oa]|Revogad[oa]|Vide|Vigência)[^)]*\)")
RE_VIGENCIA_SOLTA = re.compile(r"\s+Vigência$")


@dataclass
class Unidade:
    """O caput ou um parágrafo, com os incisos e alíneas que pertencem a ele."""

    rotulo: str  # "caput", "§ 1º", "parágrafo único"
    texto: str
    itens: list[str] = field(default_factory=list)


@dataclass
class Artigo:
    numero: str  # "7º", "10", "55-A"
    capitulo: str
    secao: str
    situacao: str = "vigente"  # ou "vetado", "revogado"
    unidades: list[Unidade] = field(default_factory=list)


def limpar(texto: str) -> str:
    """Remove as anotações de redação e normaliza os espaços."""
    texto = RE_NOTA.sub("", texto)
    texto = RE_VIGENCIA_SOLTA.sub("", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return re.sub(r"\s+([.,;:])", r"\1", texto)


def situacao(texto: str) -> str:
    """Diz se o dispositivo está vigente. Só vale quando não sobra conteúdo além da marca."""
    resto = re.sub(r"\(VETADO\)", "", limpar(texto))
    if re.sub(r"[\s.;]|\be\b", "", resto):
        return "vigente"
    return "vetado" if "(VETADO)" in texto else "revogado"


def ler_paragrafos(html: bytes) -> list[str]:
    # A página não declara o charset; o Planalto publica em cp1252.
    sopa = BeautifulSoup(html.decode("cp1252"), "html.parser")
    textos = (re.sub(r"\s+", " ", p.get_text(" ")).strip() for p in sopa.find_all("p"))
    # As tags no meio do texto deixam espaços como em "( VETADO)".
    textos = (re.sub(r"\(\s+|\s+(?=\))", lambda m: m[0].strip(), t) for t in textos)
    return [t for t in textos if t]


def _numero(digitos: str, sufixo: str | None) -> str:
    n = int(digitos.replace(" ", ""))
    return f"{n}{'º' if n < 10 else ''}{sufixo or ''}"


def _rotulo(bruto: str) -> str:
    if bruto.startswith("Parágrafo"):
        return "parágrafo único"
    return "§ " + re.sub(r"[§\s]", "", bruto).replace("°", "º")


def extrair_artigos(paragrafos: list[str]) -> list[Artigo]:
    artigos: list[Artigo] = []
    capitulo = secao = ""
    titulo_aberto = ""  # título cujo nome vem nos parágrafos seguintes (caso do Capítulo IX)
    unidade: Unidade | None = None  # None também quando o dispositivo atual não está vigente

    for p in paragrafos:
        if RE_FIM.match(p):
            break

        if RE_CAPITULO.match(p):
            capitulo, secao, titulo_aberto = limpar(p), "", "capitulo"
            continue
        if RE_SECAO.match(p):
            secao, titulo_aberto = limpar(p), "secao"
            continue

        if m := RE_ARTIGO.match(p):
            titulo_aberto = ""
            artigo = Artigo(_numero(m[1], m[2]), capitulo, secao, situacao(m[3]))
            artigos.append(artigo)
            unidade = None
            if artigo.situacao == "vigente":
                unidade = Unidade("caput", limpar(m[3]))
                artigo.unidades.append(unidade)
            continue

        if titulo_aberto:
            resto = limpar(p).rstrip("’")
            if titulo_aberto == "capitulo":
                capitulo = f"{capitulo} {resto}".strip()
            else:
                secao = f"{secao} {resto}".strip()
            continue
        if not artigos:
            continue  # ementa e preâmbulo

        if m := RE_PARAGRAFO.match(p):
            unidade = None
            if situacao(m[2]) == "vigente":
                unidade = Unidade(_rotulo(m[1]), limpar(m[2]))
                artigos[-1].unidades.append(unidade)
            continue

        # Inciso, alínea ou texto citado de outra lei (art. 60): pertence à unidade aberta.
        if unidade is None or re.fullmatch(r"[.\s]+(?:” \(NR\))?", p):
            continue
        if situacao(RE_ITEM.sub("", p)) == "vigente":
            unidade.itens.append(limpar(re.sub(r"\.{4,}", "[...]", p)))

    return artigos


def carregar(caminho: Path = HTML_PADRAO) -> list[Artigo]:
    return extrair_artigos(ler_paragrafos(caminho.read_bytes()))
