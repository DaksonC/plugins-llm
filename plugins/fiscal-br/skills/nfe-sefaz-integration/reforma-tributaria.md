# Reforma Tributária na NF-e/NFC-e (IBS, CBS e IS)

**Retrato de dez/2026. Confirme a versão vigente da NT 2025.002 antes de implementar.** As versões mudam datas e regras com frequência.

## O que é

A NT 2025.002 (RTC) adequa o leiaute da NF-e (55) e da NFC-e (65) aos tributos da Reforma do Consumo: IBS (estadual e municipal), CBS (federal) e Imposto Seletivo (IS). Base legal: LC 214/2025.

## Estrutura no XML

- **Grupo UB** (por item): informações de IBS, CBS e IS do item, separadas de ICMS/IPI/PIS/Cofins.
- **Grupo VB** (por item): valor total do item considerando os novos tributos.
- **Grupo W03** (total): totalização de IBS, CBS e IS na nota.
- Classificação tributária do item (`cClassTrib`) e CST próprios de IBS/CBS, a partir das tabelas oficiais publicadas.

## Situação em 2026

- **Obrigação legal desde 01/01/2026:** destacar IBS e CBS, para quem é obrigado pela LC 214/2025.
- **Alíquotas de teste em 2026:** CBS 0,9%, IBS estadual 0,1%, IBS municipal 0. Se o grupo for preenchido com outras alíquotas, há rejeições específicas (ex.: 1026, 1036, 1037).
- **Rejeição por ausência do grupo (1115):** estava prevista para produção em 03/08/2026 para o Regime Normal, mas a NT 2025.002 v1.51 (ago/2026) adiou a ativação para data futura. Ou seja: hoje a nota pode ser autorizada sem o grupo, **mas a obrigação legal continua**. Autorizada não é o mesmo que correta.
- **Simples Nacional, sublimite e MEI (CRT 1, 2 e 4):** cronograma próprio, com obrigatoriedade em produção prevista para 04/01/2027.

## Como implementar

1. Atualize o schema e a biblioteca/API para a versão vigente da NT.
2. Modele no cadastro de produtos e operações os dados que o contador vai definir (classificação tributária, CST de IBS/CBS, eventuais reduções). Não deduza a classificação pelo NCM sem validação fiscal.
3. Calcule por item, totalize no W03 e mantenha os tributos atuais (ICMS etc.) em paralelo: na transição, convivem.
4. Parametrize alíquotas e datas de vigência (tabela por data), não constantes no código: mudam por ano (2026 teste; 2027 em diante, novas regras).
5. Teste em homologação: nota com grupo preenchido corretamente, alíquota errada (deve rejeitar), item isento/redução, devolução referenciando nota anterior.
6. Monitore novas versões da NT: regras com "implementação futura" entram em produção depois.

## Ao responder dúvidas sobre a Reforma

- Diga a data do seu conhecimento e peça para confirmar a versão da NT.
- Separe "o que o XML exige" (técnico) de "qual tributação aplicar" (contador).
- Não afirme alíquotas de anos futuros como definitivas.
