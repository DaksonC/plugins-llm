# Rejeições frequentes no CT-e e no MDF-e

Use o **xMotivo oficial**. Códigos e textos podem mudar entre versões; a regra completa está no MOC e nas NTs vigentes.

## Fluxo e duplicidade (CT-e e MDF-e)

| cStat | Motivo (resumo) | Causa típica | Correção |
| --- | --- | --- | --- |
| 204 | Duplicidade | Retorno da autorização se perdeu (timeout/instabilidade) e o sistema reenviou | Consultar pela chave e recuperar o protocolo; não emitir de novo |
| 539 | Duplicidade com diferença na chave | Mesmo número/série já autorizado; reenvio gerou outra chave | Usar o documento autorizado; gerar a chave uma vez por documento |
| 215 / 239 | Falha de schema / versão ou envelope | XML fora do XSD, versão errada, problema na mensagem (no CT-e 4.00, corpo em GZip+Base64) | Validar no XSD da versão vigente; conferir compactação e encoding; conferir o envelope SOAP da versão síncrona |
| 297 | Assinatura difere do calculado | XML alterado depois de assinar | Assinar por último; sem pretty-print |

## Ciclo de vida do MDF-e

| cStat | Motivo (resumo) | Causa típica | Correção |
| --- | --- | --- | --- |
| 611 | Existe MDF-e não encerrado para esta placa, tipo de emitente e UF de descarregamento | Viagem anterior não encerrada | Encerrar o MDF-e anterior (se o transporte terminou) e reenviar |
| 686 | MDF-e não encerrado há mais de 30 dias para o emitente | Manifestos esquecidos em aberto | Encerrar todos os pendentes cujo transporte terminou; criar rotina de alerta |
| (varia) | Cancelamento fora do prazo | Tentativa de cancelar depois de 24 h | Encerrar e, se preciso, emitir novo MDF-e com os mesmos documentos |
| (varia) | Cancelamento de MDF-e em circulação | O MDF-e já foi consultado em barreira fiscal | Não cancela: encerrar |
| (varia) | Encerramento com autor inválido | Encerramento por terceiro sem o indicador, ou autor diferente do previsto | Conferir indicador de encerramento por terceiro e o autor do evento |
| (varia) | Informações de pagamento obrigatórias para carga lotação | Rodoviário de lotação sem `infPag` | Preencher o grupo de pagamento do frete a partir do contrato |

## CT-e: eventos

| Situação | O que fazer |
| --- | --- |
| Erro de valor ou de tomador depois de autorizado | Tomador registra **prestação em desacordo**; emitente emite **CT-e de substituição** |
| Cancelamento fora de 168 h | Procedimento da UF (não há evento automático) |
| Cancelar CT-e com MDF-e vinculado | Encerrar ou cancelar o MDF-e antes, conforme o caso |
| Tentativa de entrega frustrada | Evento de **insucesso na entrega** (110190), com hash da evidência; cancelamento pelo 110191 |
| Entrega realizada | Evento de **comprovante de entrega**, com evidência (assinatura/foto) |

## Reforma Tributária

Códigos da faixa 1000+ e regras novas do grupo IBS/CBS vêm das NTs de 2026 do CT-e. Exemplos de validação de alíquota em 2026: CBS 0,9%, IBS UF 0,1%, IBS municipal 0. Para o Simples, há regras próprias (totais de IBS/CBS do Simples iguais à soma dos itens; grupo obrigatório conforme o CST). Confirme na versão vigente.

## Código que não está aqui

1. Leia o xMotivo completo.
2. Procure a regra no MOC/NT (campo e condição).
3. Reproduza em homologação com o mesmo XML.
4. Se a regra for tributária, leve ao contador com o trecho do XML.
