"""Divide os artigos em chunks prontos para busca.

Cada chunk é um caput ou um parágrafo inteiro, com seus incisos. Quando passa do
limite, a divisão acontece entre incisos, nunca no meio de um, e a frase de abertura
se repete em cada parte: "X - para a proteção do crédito" não significa nada sem
"O tratamento de dados pessoais somente poderá ser realizado nas seguintes hipóteses:".
Pelo mesmo motivo, um inciso e suas alíneas ficam juntos mesmo que passem do limite.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from lgpd_rag.ingestao import FONTE, Artigo, Unidade, carregar

MAX_CARACTERES = 1200
RE_ALINEA = re.compile(r"^[a-z]\)\s")


@dataclass(frozen=True)
class Chunk:
    id: str  # "art-7-par-5", "art-5-caput-2"
    citacao: str  # "LGPD, art. 7º, § 5º"
    contexto: str  # capítulo e seção
    texto: str
    fonte: str = FONTE

    @property
    def texto_para_busca(self) -> str:
        """O que vai para o embedding e para a busca por palavra-chave."""
        return f"{self.citacao}. {self.contexto}\n{self.texto}"


def _grupos(itens: list[str]) -> list[str]:
    """Junta cada inciso com as alíneas dele, para que não se separem."""
    grupos: list[str] = []
    for item in itens:
        if RE_ALINEA.match(item) and grupos:
            grupos[-1] += "\n" + item
        else:
            grupos.append(item)
    return grupos


def _partes(unidade: Unidade, max_caracteres: int) -> list[str]:
    partes: list[str] = []
    atual = unidade.texto
    for grupo in _grupos(unidade.itens):
        candidato = f"{atual}\n{grupo}"
        # Uma parte sempre leva ao menos um inciso, mesmo que ele sozinho passe do limite.
        if len(candidato) > max_caracteres and atual != unidade.texto:
            partes.append(atual)
            candidato = f"{unidade.texto}\n{grupo}"
        atual = candidato
    return [*partes, atual]


def _id(artigo: Artigo, unidade: Unidade) -> str:
    numero = artigo.numero.replace("º", "").lower()
    if unidade.rotulo == "caput":
        rotulo = "caput"
    elif unidade.rotulo == "parágrafo único":
        rotulo = "par-unico"
    else:
        rotulo = "par-" + re.sub(r"[§º\s]", "", unidade.rotulo).lower()
    return f"art-{numero}-{rotulo}"


def gerar_chunks(artigos: list[Artigo], max_caracteres: int = MAX_CARACTERES) -> list[Chunk]:
    chunks: list[Chunk] = []
    for artigo in artigos:
        contexto = " > ".join(t for t in (artigo.capitulo, artigo.secao) if t)
        for unidade in artigo.unidades:
            partes = _partes(unidade, max_caracteres)
            for n, texto in enumerate(partes, start=1):
                chunks.append(
                    Chunk(
                        id=_id(artigo, unidade) + (f"-{n}" if len(partes) > 1 else ""),
                        citacao=f"LGPD, art. {artigo.numero}, {unidade.rotulo}",
                        contexto=contexto,
                        texto=texto,
                    )
                )
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera os chunks da LGPD em JSONL.")
    parser.add_argument("--saida", type=Path, default=Path("data/processed/chunks.jsonl"))
    parser.add_argument("--max-caracteres", type=int, default=MAX_CARACTERES)
    args = parser.parse_args()

    chunks = gerar_chunks(carregar(), args.max_caracteres)
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open("w", encoding="utf-8", newline="\n") as arquivo:
        for chunk in chunks:
            arquivo.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")

    tamanhos = sorted(len(c.texto) for c in chunks)
    print(f"{len(chunks)} chunks em {args.saida}")
    print(f"caracteres: mediana {tamanhos[len(tamanhos) // 2]}, maior {tamanhos[-1]}")


if __name__ == "__main__":
    main()
