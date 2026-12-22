# Como ler e conferir códigos da BNCC

Use para **conferir o formato** de um código. O formato certo não garante que o código existe: confirme no documento da BNCC (ou no currículo da rede).

## Ensino Fundamental — `EF06MA01`

| Parte | Significado |
| --- | --- |
| `EF` | Ensino Fundamental |
| `06` | Ano (01 a 09). Pode indicar blocos: `15` (1º ao 5º), `35` (3º ao 5º), `12` (1º e 2º), `67` (6º e 7º), `69` (6º ao 9º), `89` (8º e 9º) |
| `MA` | Componente |
| `01` | Número da habilidade |

Componentes: `LP` Língua Portuguesa · `AR` Arte · `EF` Educação Física · `LI` Língua Inglesa · `MA` Matemática · `CI` Ciências · `GE` Geografia · `HI` História · `ER` Ensino Religioso.

Exemplo de bloco: `EF67LP33` = Ensino Fundamental, 6º e 7º anos, Língua Portuguesa, habilidade 33.

## Educação Infantil — `EI03EF01`

| Parte | Significado |
| --- | --- |
| `EI` | Educação Infantil |
| `01` / `02` / `03` | Faixa etária: bebês (0 a 1 ano e 6 meses) / crianças bem pequenas (1 ano e 7 meses a 3 anos e 11 meses) / crianças pequenas (4 anos a 5 anos e 11 meses) |
| `EF` | Campo de experiências |
| `01` | Número do objetivo de aprendizagem e desenvolvimento |

Campos de experiências: `EO` O eu, o outro e o nós · `CG` Corpo, gestos e movimentos · `TS` Traços, sons, cores e formas · `EF` Escuta, fala, pensamento e imaginação · `ET` Espaços, tempos, quantidades, relações e transformações.

Na Educação Infantil fala-se em **objetivos de aprendizagem e desenvolvimento** e **direitos de aprendizagem** (conviver, brincar, participar, explorar, expressar, conhecer-se), não em "habilidades".

## Ensino Médio — `EM13LGG101`

| Parte | Significado |
| --- | --- |
| `EM` | Ensino Médio |
| `13` | 1ª a 3ª série (a habilidade pode ser trabalhada em qualquer série) |
| `LGG` | Área (`LGG` Linguagens, `MAT` Matemática, `CNT` Ciências da Natureza, `CHS` Ciências Humanas e Sociais) ou `LP` para Língua Portuguesa |
| `1` | Competência específica da área |
| `01` | Número da habilidade |

## BNCC Computação

Complemento à BNCC (Parecer CNE/CEB nº 2/2022 e Resolução CNE/CEB nº 1/2022), organizado em eixos como pensamento computacional, mundo digital e cultura digital. Usa códigos próprios com `CO` no lugar do componente (ex.: formato `EF01CO01`). Confira a lista oficial antes de usar.

## Expressões regulares para checar o formato

```
Educação Infantil:  ^EI0[1-3](EO|CG|TS|EF|ET)\d{2}$
Ensino Fundamental: ^EF(0[1-9]|15|35|12|67|69|89)(LP|AR|EF|LI|MA|CI|GE|HI|ER|CO)\d{2}$
Ensino Médio:       ^EM13(LGG|MAT|CNT|CHS)\d{3}$|^EM13LP\d{2}$
```

## As 10 competências gerais (resumo)

1. Conhecimento · 2. Pensamento científico, crítico e criativo · 3. Repertório cultural · 4. Comunicação · 5. Cultura digital · 6. Trabalho e projeto de vida · 7. Argumentação · 8. Autoconhecimento e autocuidado · 9. Empatia e cooperação · 10. Responsabilidade e cidadania.
