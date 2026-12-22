# eSocial: referência rápida para integração

Retrato de dez/2026, leiaute S-1.3. Confirme sempre no Manual do Desenvolvedor, no Manual de Orientação (MOS) e nas NTs vigentes.

## Identificador do evento (`Id`)

```
ID + tpInsc(1) + nrInsc(14) + AAAAMMDDhhmmss(14) + sequencial(5)   = 36 caracteres
```

- `tpInsc`: tipo de inscrição do empregador (ex.: 1 = CNPJ, 2 = CPF).
- `nrInsc`: inscrição com 14 posições (completar à direita/esquerda conforme o manual; com o CNPJ alfanumérico, pode conter letras).
- Data e hora da geração + sequencial para diferenciar eventos gerados no mesmo segundo.
- Gere uma vez por evento lógico e persista. Nunca reaproveite.

## Assinatura

- XMLDSig envelopada sobre o evento, referência ao `Id`, algoritmo **RSA-SHA256**.
- Certificado ICP-Brasil do empregador, ou de procurador com procuração eletrônica válida.
- Assine por último; não reformatar depois.

## Webservices (visão geral)

| Serviço | Para quê |
| --- | --- |
| Envio de lote de eventos | Recebe o lote assinado e devolve protocolo |
| Consulta ao resultado do processamento do lote | Pelo protocolo: situação do lote e de cada evento (recibo ou ocorrências) |
| Consulta aos identificadores dos eventos | Lista `Id`/recibos por empregador, tabela ou trabalhador e período |
| Download de eventos | Baixa XMLs de eventos já aceitos (por `Id` ou recibo) |

Há limite de eventos por lote (historicamente 50) e regras de lote por grupo: confira no Manual do Desenvolvedor.

## Grupos e ordem de precedência

| Ordem | Grupo | Exemplos |
| --- | --- | --- |
| 1 | Informações do empregador e tabelas | S-1000, S-1005, S-1010 (rubricas), S-1020, S-1070 |
| 2 | Não periódicos | S-2190, S-2200 (admissão), S-2205, S-2206, S-2230 (afastamento), S-2299 (desligamento), S-2300/S-2399 (sem vínculo), S-2400s (benefícios), S-2500 (processo trabalhista) |
| 2 | SST | S-2210 (CAT), S-2220 (monitoramento da saúde), S-2240 (condições ambientais) |
| 3 | Periódicos | S-1200 (remuneração), S-1202, S-1207, S-1210 (pagamentos), S-1260, S-1270, S-1280 |
| 4 | Fechamento | S-1299 (fechamento), S-1298 (reabertura) |
| — | Exclusão | S-3000 |
| retorno | Totalizadores | S-5001, S-5002, S-5003 (FGTS), S-5011, S-5013 |

Regras práticas:

- Rubrica (S-1010) antes da remuneração que a usa.
- Admissão (S-2200/S-2300) antes de qualquer evento do trabalhador.
- Remuneração (S-1200...) antes do pagamento (S-1210) que referencia seus demonstrativos.
- Fechamento sozinho, depois de todos os periódicos processados; não envie nada do período durante o processamento do fechamento.
- Eventos periódicos têm chave de identificação (ex.: CPF + período de apuração + indicador de guia): um segundo evento "original" com a mesma chave é rejeitado; use retificação.

## Retificação × exclusão

| Situação | Ação |
| --- | --- |
| Conteúdo errado, evento devido | Retificar: mesmo evento, `indRetif=2`, `nrRecibo` do original |
| Evento não deveria existir | S-3000 com o recibo |
| Período já fechado | S-1298 (reabrir) → corrigir → S-1299 (fechar) |
| Evento com dependentes | Tratar dependentes primeiro (ex.: pagamento antes de excluir remuneração) conforme o manual |

## Checklist de homologação (produção restrita)

- [ ] `esocial_lote_check.py` sem erros; XMLs validados no XSD da versão
- [ ] Ciclo completo: S-1000 → tabelas → admissão → remuneração → pagamento → fechamento
- [ ] Retificação de um S-1200 e de um S-2206
- [ ] Exclusão por S-3000
- [ ] Reabertura e novo fechamento
- [ ] Falha de comunicação simulada: o sistema consulta antes de reenviar
- [ ] Recibos e totalizadores persistidos
- [ ] Logs sem dados pessoais em texto aberto
