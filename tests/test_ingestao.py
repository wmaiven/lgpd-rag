import pytest

from lgpd_rag.ingestao import carregar, extrair_artigos, limpar, situacao


@pytest.fixture(scope="module")
def lei():
    return {a.numero: a for a in carregar()}


def test_todos_os_artigos_na_ordem():
    numeros = [a.numero for a in carregar()]
    principais = [n for n in numeros if "-" not in n]
    assert principais == [f"{n}º" if n < 10 else str(n) for n in range(1, 66)]
    acrescidos = [f"55-{c}" for c in "ABCDEFGHIJKLM"] + ["58-A", "58-B"]
    assert [n for n in numeros if "-" in n] == acrescidos


def test_vetados_e_revogados_nao_tem_texto(lei):
    vetados = {n for n, a in lei.items() if a.situacao == "vetado"}
    assert vetados == {"28", "55", "56", "57", "58", "59"}
    assert {n for n, a in lei.items() if a.situacao == "revogado"} == {"55-B"}
    assert all(not lei[n].unidades for n in vetados | {"55-B"})


def test_paragrafos_do_art_7(lei):
    # Os §§ 1º e 2º foram revogados em 2019.
    assert [u.rotulo for u in lei["7º"].unidades] == [
        "caput", "§ 3º", "§ 4º", "§ 5º", "§ 6º", "§ 7º",
    ]
    assert len(lei["7º"].unidades[0].itens) == 10


def test_incisos_vetados_ficam_de_fora(lei):
    caput = lei["52"].unidades[0]
    romanos = [i.split(" ")[0] for i in caput.itens]
    assert romanos == ["I", "II", "III", "IV", "V", "VI", "X", "XI", "XII"]


def test_titulo_quebrado_em_varios_paragrafos(lei):
    a = lei["55-A"]
    assert a.capitulo.startswith("CAPÍTULO IX DA AGÊNCIA NACIONAL")
    assert a.secao == "Seção I Da Agência Nacional de Proteção de Dados"
    assert "Lei nº 15.352" not in a.capitulo


def test_secao_nao_vaza_para_o_capitulo_seguinte(lei):
    assert lei["16"].secao.startswith("Seção IV")
    assert lei["17"].secao == ""


def test_artigos_citados_no_art_60_nao_viram_artigos_da_lgpd(lei):
    itens = " ".join(lei["60"].unidades[0].itens)
    assert "“Art. 7º" in itens and "“Art. 16." in itens
    assert "aplicação de internet" not in " ".join(lei["7º"].unidades[0].itens)


def test_nenhuma_anotacao_sobra_no_texto(lei):
    for a in lei.values():
        for u in a.unidades:
            texto = " ".join([u.texto, *u.itens])
            for marca in ("Redação dada", "(Incluíd", "(Revogad", "VETADO", "(Vigência"):
                assert marca not in texto, (a.numero, u.rotulo)


def test_preambulo_e_assinaturas_ficam_de_fora(lei):
    ultimo = lei["65"].unidades[-1]
    assert "Brasília" not in " ".join([ultimo.texto, *ultimo.itens])


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("(VETADO); e", "vetado"),
        ("(Revogado). (Redação dada pela Lei nº 13.853, de 2019) Vigência", "revogado"),
        ("os dados tratados. (Incluído pela Lei nº 13.853, de 2019)", "vigente"),
    ],
)
def test_situacao(texto, esperado):
    assert situacao(texto) == esperado


def test_limpar_preserva_parenteses_da_lei():
    assert limpar("multa de até 2% (dois por cento) ; (Vigência)") == "multa de até 2% (dois por cento);"


def test_inciso_de_paragrafo_revogado_nao_vai_para_o_anterior():
    a = extrair_artigos(["Art. 1º Regra.", "§ 1º (Revogado).", "I - sobra;"])[0]
    assert [u.rotulo for u in a.unidades] == ["caput"]
    assert a.unidades[0].itens == []
