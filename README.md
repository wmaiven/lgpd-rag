# lgpd-rag

Perguntas e respostas sobre a LGPD (Lei nº 13.709/2018) com RAG, citando o artigo e o
parágrafo de onde saiu cada resposta.

Em construção. Pronto até agora: ingestão e chunking.

## Como rodar

Precisa do [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run python -m lgpd_rag.chunking   # gera data/processed/chunks.jsonl
```

## Ingestão

`data/raw/lei-13709.htm` é o texto compilado publicado pelo
[Planalto](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm),
baixado em 23/12/2026. Fica no repositório para que os testes e a avaliação sejam reproduzíveis.

O parser devolve artigo > caput ou parágrafo > incisos e alíneas. São 80 artigos, 7 deles
vetados ou revogados. Alguns casos que a fonte obriga a tratar:

- a página não declara o charset (é cp1252);
- o art. 57 está escrito como `Art. 5 7.`;
- o art. 60 cita os arts. 7º e 16 do Marco Civil da Internet, que não podem virar artigos da LGPD;
- anotações como `(Redação dada pela Lei nº 13.853, de 2019)` não são texto da lei e são removidas.

## Chunking

Cada chunk é um caput ou um parágrafo inteiro. Acima de 1200 caracteres, a divisão acontece
entre incisos, e a frase de abertura se repete em cada parte. O resultado são 205 chunks, com
mediana de 247 caracteres.

A alternativa comum, cortar a cada N caracteres com sobreposição, perde a citação exata e separa
incisos da frase que lhes dá sentido. Se a escolha melhora mesmo a recuperação é algo a medir na
etapa de avaliação, não a supor.

## Próximas etapas

- [x] Ingestão e chunking
- [ ] Embeddings e busca híbrida
- [ ] Geração da resposta com citação da fonte
- [ ] Conjunto de avaliação: recall@k e fidelidade
- [ ] API com FastAPI e Docker

Projeto de estudo. Não substitui orientação jurídica.
