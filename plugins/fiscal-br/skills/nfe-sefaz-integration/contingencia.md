# Contingência: quando e como

Confirme prazos e modalidades aceitas na UF do emitente: a legislação estadual pode restringir.

## Tipos de emissão (`tpEmis`)

| tpEmis | Modalidade | Modelo | Como funciona |
| --- | --- | --- | --- |
| 1 | Normal | 55 e 65 | Autorização na SEFAZ da UF (ou autorizador vinculado) |
| 4 | EPEC (Evento Prévio de Emissão em Contingência) | 55 | Envia um evento com dados resumidos ao Ambiente Nacional; depois transmite a NF-e completa à SEFAZ de origem (prazo de até 168 h pelo Ajuste SINIEF 07/05 e MOC) |
| 5 | FS-DA (formulário de segurança) | 55 | DANFE impresso em formulário de segurança; transmissão posterior. Pouco usado hoje |
| 6 | SVC-AN | 55 | Autorização na SEFAZ Virtual de Contingência do Ambiente Nacional |
| 7 | SVC-RS | 55 | Autorização na SEFAZ Virtual do Rio Grande do Sul |
| 9 | Offline | 65 | NFC-e emitida no PDV sem autorização imediata; transmissão posterior, em regra em até 24 h |

Cada UF é vinculada a SVC-AN **ou** SVC-RS. Use a tabela de vínculos do Portal Nacional da NF-e; não fixe no código sem fonte.

## Passo a passo

1. **Detectar indisponibilidade** com critério objetivo: timeout ou erro de comunicação repetido, ou consulta de status do serviço indicando paralisação. Use um disjuntor (circuit breaker) por UF para não martelar a SEFAZ (evita 656).
2. **Antes de mudar de modalidade por timeout:** consulte pela chave se a tentativa normal foi autorizada. Se foi, use-a. A nota em contingência terá **outra chave** (o `tpEmis` compõe a chave), e as duas não podem coexistir.
3. **Gerar em contingência:** mesmo número e série, `tpEmis` da modalidade, `dhCont` (data/hora de entrada em contingência) e `xJust` (justificativa, 15 a 256 caracteres). Nova chave.
4. **Assinar e emitir:** SVC autoriza na hora. EPEC autoriza o evento. Offline (NFC-e) gera o DANFE com a expressão de contingência e o QR Code correspondente.
5. **Transmitir pendentes:** ao normalizar, transmita a nota completa (EPEC, offline) mantendo a chave gerada em contingência. Fila persistente, com retry e alerta antes de estourar o prazo.
6. **Sair da contingência:** volte ao `tpEmis=1` só depois de confirmar que o serviço normal está estável.
7. **Rejeição na transmissão posterior:** a operação já aconteceu. Corrija e reenvie dentro do prazo; se a rejeição for impeditiva, siga o procedimento da UF.

## Armadilhas

- Entrar em contingência sem consultar a tentativa normal → duas notas para a mesma venda.
- Fila de pendentes em memória → notas perdidas ao reiniciar o PDV.
- Esquecer de transmitir → nota fora do prazo e rejeições de data (228).
- Cancelar ou emitir CC-e antes de a nota de contingência estar autorizada: não é possível.
- Hard-code da SVC: o vínculo pode mudar.
