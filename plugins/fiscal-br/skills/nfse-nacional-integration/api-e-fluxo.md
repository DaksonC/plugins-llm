# API da Sefin Nacional e ADN: referência rápida

Retrato de dez/2026. Confirme caminhos e versões nos manuais da documentação técnica do Portal da NFS-e (manual de contribuintes da API do Emissor Público, manual das APIs do ADN, Anexo I – DPS/NFS-e e Anexo II – Eventos).

## Ambientes

- **Produção restrita:** mesmas APIs da produção, em endereços próprios, para testes. Use sempre antes de produção.
- **Produção.**
- Autenticação: **mTLS** com certificado ICP-Brasil (A1 ou A3) do contribuinte ou de quem tem procuração. Sem o certificado na conexão TLS, a API recusa (403).

## Identificadores

**Id da DPS (45 caracteres):** `DPS` + 42 dígitos:

| Parte | Tamanho |
| --- | --- |
| Código IBGE do município emissor | 7 |
| Tipo de inscrição federal (1 = CPF, 2 = CNPJ) | 1 |
| Inscrição federal (CPF completado com zeros à esquerda) | 14 |
| Série da DPS | 5 |
| Número da DPS | 15 |

Monte com zeros à esquerda e valide o tamanho antes de assinar. É determinístico: use como chave de idempotência.

**Chave de acesso da NFS-e:** 50 dígitos, gerada pela Sefin Nacional ao gerar a nota.

## Endpoints principais (contribuinte)

| Método e caminho | Para quê |
| --- | --- |
| `POST /nfse` | Envia a DPS (XML assinado, GZip + Base64 no JSON). Retorna o XML da NFS-e gerada ou a rejeição |
| `GET /nfse/{chaveAcesso}` | Consulta a NFS-e pela chave |
| `GET /dps/{id}` | Recupera a chave da NFS-e a partir do Id da DPS (só para atores da nota: prestador, tomador, intermediário). Use após timeout |
| `HEAD /dps/{id}` | Verifica se a NFS-e da DPS foi gerada, sem retornar a chave |
| `POST /nfse/{chaveAcesso}/eventos` | Registra pedido de evento (cancelamento, substituição etc.) |
| `GET /nfse/{chaveAcesso}/eventos` | Lista eventos da nota (há variações por tipo e sequencial) |

Existe também rota específica para emissão por decisão administrativa ou judicial; use só nesses casos.

## ADN (Ambiente de Dados Nacional)

- Centraliza NFS-e e eventos de todos os municípios integrados.
- **Distribuição por NSU** para contribuintes: baixar notas em que você é ator (ex.: notas recebidas como tomador). Consuma de forma incremental, guardando o último NSU, e respeite limites de consulta.
- Municípios com sistema próprio compartilham seus documentos com o ADN; por isso notas desses municípios podem aparecer na distribuição mesmo sem emissão pela Sefin Nacional.

## Ordem de montagem do envio

```
dados da prestação
   → XML da DPS (leiaute vigente, Id com 45 caracteres)
   → validar no XSD
   → assinar (XMLDSig, referência ao Id da infDPS)
   → GZip
   → Base64 (sem quebras de linha)
   → JSON do POST /nfse
   → mTLS
```

Qualquer alteração depois da assinatura (indentação, encoding, reordenação) invalida a nota.

## Tratamento de resposta

- **Sucesso:** decodifique (Base64 → GZip) o XML da NFS-e, guarde-o íntegro, extraia a chave de 50 dígitos e atualize o status.
- **Rejeição:** guarde código e mensagem, marque `REJEITADA`, corrija e reenvie a mesma série/número.
- **Timeout / 5xx:** não reenvie de imediato. `GET /dps/{id}`; se houver chave, `GET /nfse/{chave}`; se não houver, reenvie a **mesma** DPS com backoff.

## Armadilhas conhecidas

- 403 por mTLS mal configurado (cliente HTTP não envia certificado, cadeia ICP-Brasil ausente no servidor/contêiner).
- Base64 com quebras de linha ou URL-safe, ou GZip aplicado antes da assinatura.
- Timeout entre a Sefin e as bases do município: trate como indisponibilidade temporária, não como erro de dados.
- Município do prestador fora do Emissor Nacional (sistema próprio): a emissão pode seguir pela API municipal.
- DANFSe: a API oficial de geração foi descontinuada para sistemas integrados (NT 008/2026). Gere no seu sistema, a partir do XML.
