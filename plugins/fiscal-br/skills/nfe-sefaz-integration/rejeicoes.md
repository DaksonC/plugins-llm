# Rejeições frequentes: causa e correção

Use o **xMotivo oficial** do retorno. Esta lista cobre os códigos que mais aparecem em integrações; o Manual de Orientação do Contribuinte (MOC) e as Notas Técnicas vigentes têm a regra completa de cada um. Textos e regras podem mudar com novas NTs.

## Fluxo e duplicidade

| cStat | Motivo (resumo) | Causa típica em integração | Correção |
| --- | --- | --- | --- |
| 204 | Duplicidade de NF-e | O retorno da autorização anterior se perdeu (timeout) e o sistema reenviou a mesma nota | Consultar a situação pela chave, recuperar o protocolo e montar o `nfeProc`. Não emitir de novo |
| 539 | Duplicidade de NF-e, com diferença na chave de acesso | Mesmo número e série já autorizados, mas a nova tentativa gerou outra chave (mudou `cNF`, `dhEmi`, `tpEmis`) | Consultar a nota autorizada pelo número/série; usar essa. Corrigir o código para gerar a chave uma vez por nota |
| 206 | NF-e já está inutilizada | Número inutilizado e depois usado | Usar outro número; revisar a rotina de inutilização |
| 218 | NF-e já está cancelada | Tentativa de evento ou reenvio em nota cancelada | Tratar o status local |
| 656 | Consumo indevido | Consultas repetidas em loop (status do serviço, distribuição DF-e, consulta de cadastro) | Respeitar intervalos, cache de status, NSU incremental, backoff |
| 452 | Lote com 1 NF-e com `indSinc=0` | Envio assíncrono de lote unitário (NT 2025.001) | Usar `indSinc=1` |

## Schema e estrutura

| cStat | Motivo (resumo) | Causa típica | Correção |
| --- | --- | --- | --- |
| 225 | Falha no schema XML | Tag obrigatória vazia, ordem errada, tipo/tamanho inválido, caractere especial, espaço sobrando, schema de versão errada | Validar contra o XSD da versão vigente antes de enviar; normalizar texto (trim, remover quebras); escapar `&`, `<`, `>` |
| 215 / 216 / 217 | Falha no schema / chave / NF-e inexistente (conforme serviço) | XML do pedido de evento ou consulta montado errado | Validar o XML de cada serviço com o XSD correspondente |
| 253 | Dígito verificador da chave inválido | Cálculo do DV (módulo 11) errado | Recalcular o DV da chave de 43 dígitos |

## Assinatura e certificado

| cStat | Motivo (resumo) | Causa típica | Correção |
| --- | --- | --- | --- |
| 297 | Valor da assinatura difere do calculado | XML alterado depois de assinar (indentação, encoding, reordenação), canonicalização errada | Assinar por último; enviar o XML exatamente como assinado; sem pretty-print |
| 298 | Assinatura difere do padrão | Algoritmo, transformações ou referência fora do padrão | Seguir o padrão do manual (assinatura envelopada do `infNFe`, referência pelo `Id`) |
| 213 | CNPJ-base do emitente difere do certificado | Certificado de outra empresa/raiz de CNPJ | Usar o certificado do emitente correto |
| 294 / 296 | Certificado revogado / erro na LCR | Certificado revogado ou cadeia/LCR inacessível | Renovar certificado; garantir cadeia ICP-Brasil no servidor |

## Cadastro e habilitação

| cStat | Motivo (resumo) | Causa típica | Correção |
| --- | --- | --- | --- |
| 203 | Emissor não habilitado | Credenciamento para NF-e/NFC-e não feito na UF ou IE errada | Habilitar o contribuinte na SEFAZ; conferir IE |
| 205 | NF-e denegada | Irregularidade cadastral do emitente ou destinatário | Número fica usado; resolver a situação cadastral; emitir nova nota com outro número |
| 210 / 234 | IE do destinatário não informada / não vinculada ao CNPJ | Cadastro do cliente errado; indicador `indIEDest` incoerente | Conferir IE no cadastro centralizado (CCC/SINTEGRA); ajustar `indIEDest` (1 contribuinte, 2 isento, 9 não contribuinte) |
| 228 | Data de emissão muito atrasada | Nota gerada e enviada muito depois (fila travada, contingência esquecida) | Monitorar fila; emitir com data atual |

## Valores e tributos

| cStat | Motivo (resumo) | Causa típica | Correção |
| --- | --- | --- | --- |
| 564 | Total do produto difere da soma dos itens | Arredondamento diferente entre item e total | Calcular cada item com 2 casas e somar os valores já arredondados |
| 519 | CFOP de saída em NF-e de entrada (ou vice-versa) | `tpNF` incoerente com o CFOP | Alinhar `tpNF` e CFOP (decisão fiscal confirmada pelo contador) |
| NCM inválido | (código varia) NCM inexistente ou extinto | Tabela TIPI desatualizada no cadastro | Atualizar NCM no cadastro de produtos |

## Reforma Tributária (IBS/CBS)

Códigos da faixa 1000+ (ex.: 1026, 1036, 1037, 1115) vêm da NT 2025.002. Veja [reforma-tributaria.md](reforma-tributaria.md).

## Código que não está aqui

1. Leia o xMotivo completo.
2. Procure a regra de validação no MOC/NT (ela diz qual campo e qual condição).
3. Reproduza em homologação com o mesmo XML.
4. Se a regra for tributária, leve ao contador com o trecho do XML e a regra.
