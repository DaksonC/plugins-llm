# Estrutura dos layouts CNAB

Referência genérica do padrão Febraban. **O manual do seu banco prevalece** em tudo o que for específico (campos, segmentos, códigos, versões).

## Regras de preenchimento (240 e 400)

| Tipo | Regra |
| --- | --- |
| Numérico (`9`) | Alinhado à direita, zeros à esquerda, sem sinal, sem pontuação. Não usado: zeros |
| Alfanumérico (`X`) | Alinhado à esquerda, brancos à direita. Maiúsculas, sem acentos nem ç. Não usado: brancos |
| Decimal (`V`) | Vírgula assumida: em `9(5)V9(2)`, `876,54` vira `0087654` |
| Data | `DDMMAAAA` (240); no 400, muitos bancos usam `DDMMAA`: confira |
| Linha | Exatamente 240 ou 400 posições; em geral CRLF |
| Encoding | ASCII |

## CNAB 240

Um arquivo tem um header, um ou mais lotes e um trailer:

```
Header de arquivo        tipo 0
  Header de lote         tipo 1
    Detalhes             tipo 3  (segmentos)
  Trailer de lote        tipo 5
  ... outros lotes ...
Trailer de arquivo       tipo 9
```

Campos de controle comuns a todos os registros:

| Posição | Campo |
| --- | --- |
| 1–3 | Código do banco na compensação |
| 4–7 | Lote de serviço (`0000` no header de arquivo; `9999` no trailer de arquivo; 0001, 0002... nos lotes) |
| 8 | Tipo de registro (0, 1, 3, 5, 9) |

Nos detalhes (tipo 3):

| Posição | Campo |
| --- | --- |
| 9–13 | Número sequencial do registro no lote |
| 14 | Código do segmento (P, Q, T, U, A, B, J...) |

Totais (conferidos pelo `cnab_check.py`):

| Registro | Posição | Conteúdo |
| --- | --- | --- |
| Trailer de lote (5) | 18–23 | Quantidade de registros do lote (header + detalhes + trailer) |
| Trailer de arquivo (9) | 18–23 | Quantidade de lotes |
| Trailer de arquivo (9) | 24–29 | Quantidade de registros do arquivo |

Header de arquivo: posição 143 = código remessa (1) / retorno (2) no padrão Febraban.

### Segmentos de cobrança (boleto)

| Sentido | Obrigatórios | Opcionais (variam por banco) |
| --- | --- | --- |
| Remessa | P (título), Q (pagador) | R (multa/descontos), S (mensagens), Y-xx (beneficiário final, QR Code Pix, etc.) |
| Retorno | T (título e movimento), U (valores e datas) | Y-xx (ex.: dados do QR Code) |

Para instruções e alterações, o segmento Q costuma ser opcional.

### Segmentos de pagamento

| Modalidade | Segmentos típicos |
| --- | --- |
| Crédito em conta, TED, Pix por dados bancários ou chave | A + B |
| Boletos de terceiros | J (+ J-52 com pagador/beneficiário) |
| Pix por QR Code | J + J-52 Pix (dinâmico; estático conforme o banco) |
| Tributos/concessionárias | O, N (conforme o banco) |

A "forma de lançamento" no header de lote define a modalidade; códigos variam: use o manual.

## CNAB 400

```
Header      tipo 0  (posição 1)
Detalhes    tipo 1  (e outros tipos conforme o banco: 2, 5, 7, 8...)
Trailer     tipo 9
```

| Posição | Campo |
| --- | --- |
| 1 | Tipo de registro |
| 395–400 | Número sequencial do registro no arquivo (000001, 000002...) |

O 400 é mais simples e mais diferente entre bancos: quase todos os campos do detalhe são específicos do banco.

## Códigos de movimento

Retornos trazem um código de movimento por título (entrada confirmada, rejeitada, liquidação, baixa, alteração...) e códigos de motivo/ocorrência. Os números mudam de banco para banco e de versão para versão. Monte uma tabela por banco a partir do manual e teste com retornos reais de homologação.

## Checklist de homologação

- [ ] `cnab_check.py` sem erros
- [ ] Linha de cada segmento conferida com a régua contra o manual
- [ ] Remessa com títulos variados: com/sem multa, juros, desconto, CPF e CNPJ, valores com centavos
- [ ] Retorno de homologação lido e conciliado: entrada confirmada, rejeitada, liquidação, baixa
- [ ] Reprocessar o mesmo retorno não altera nada
- [ ] Boleto híbrido: segmento Y correto e QR Code lido no retorno (se usar)
- [ ] CNPJ alfanumérico tratado como texto (preparação para a versão do banco que o aceitar)
