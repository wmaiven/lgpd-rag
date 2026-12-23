import pytest

from lgpd_rag.chunking import MAX_CARACTERES, gerar_chunks
from lgpd_rag.ingestao import Artigo, Unidade, carregar


@pytest.fixture(scope="module")
def chunks():
    return {c.id: c for c in gerar_chunks(carregar())}


def test_ids_unicos(chunks):
    assert len(chunks) == len(gerar_chunks(carregar()))


def test_nenhum_texto_da_lei_se_perde(chunks):
    tudo = "\n".join(c.texto for c in chunks.values())
    for artigo in carregar():
        for unidade in artigo.unidades:
            for trecho in [unidade.texto, *unidade.itens]:
                assert trecho in tudo, (artigo.numero, unidade.rotulo)


def test_so_passa_do_limite_quem_e_um_unico_inciso_com_alineas(chunks):
    grandes = {i for i, c in chunks.items() if len(c.texto) > MAX_CARACTERES}
    assert grandes == {"art-11-caput-2", "art-50-par-2-1"}


def test_citacao_e_contexto(chunks):
    chunk = chunks["art-7-par-5"]
    assert chunk.citacao == "LGPD, art. 7º, § 5º"
    assert "Requisitos para o Tratamento" in chunk.contexto
    assert chunk.texto_para_busca.startswith("LGPD, art. 7º, § 5º. CAPÍTULO II")


def test_partes_repetem_a_frase_de_abertura(chunks):
    partes = [c for i, c in chunks.items() if i.startswith("art-5-caput-")]
    assert len(partes) > 1
    assert all(p.texto.startswith("Para os fins desta Lei, considera-se:\n") for p in partes)


def test_alineas_ficam_com_o_inciso():
    unidade = Unidade("caput", "Regra:", ["I - um;", "a) primeira;", "b) segunda;", "II - dois."])
    textos = [c.texto for c in gerar_chunks([Artigo("1º", "", "", unidades=[unidade])], 30)]
    assert textos == ["Regra:\nI - um;\na) primeira;\nb) segunda;", "Regra:\nII - dois."]


def test_inciso_maior_que_o_limite_nao_gera_parte_vazia():
    unidade = Unidade("caput", "Regra:", ["I - " + "x" * 100, "II - y"])
    textos = [c.texto for c in gerar_chunks([Artigo("1º", "", "", unidades=[unidade])], 50)]
    assert len(textos) == 2
    assert all("\n" in t for t in textos)


def test_artigo_vetado_nao_gera_chunk(chunks):
    assert not [i for i in chunks if i.startswith("art-28-")]
