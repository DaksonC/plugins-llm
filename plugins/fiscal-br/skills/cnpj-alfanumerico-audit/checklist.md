# Checklist do CNPJ alfanumérico

Use `12.ABC.345/01DE-35` (exemplo oficial da Receita) como caso de teste em cada item.

## Banco de dados
- [ ] Nenhuma coluna de CNPJ em tipo numérico (`bigint`, `int`, `numeric`, `number`, `long`)
- [ ] Coluna `CHAR(14)`/`VARCHAR(14)`, sem máscara, em maiúsculas
- [ ] Raiz do CNPJ (8 primeiros caracteres) também em texto, se existir coluna derivada
- [ ] Índices, chaves estrangeiras, constraints `CHECK` (ex.: `~ '^[0-9]{14}$'`) e particionamento revistos
- [ ] Views, procedures, triggers e jobs de ETL revistos
- [ ] Collation/comparação: dados gravados já em maiúsculas

```sql
-- Postgres: achar colunas suspeitas
select table_name, column_name, data_type
from information_schema.columns
where column_name ilike '%cnpj%' or column_name ilike '%documento%';
```

## Back-end
- [ ] Normalização remove só `. / -` e espaços; nada de `\D`
- [ ] Validação aceita `[0-9A-Z]{12}[0-9]{2}`
- [ ] DV calcula com `ASCII − 48` por caractere
- [ ] Nenhum `parseInt`/`Number`/`Long`/`int64` sobre CNPJ
- [ ] Comparações e buscas usam o valor normalizado (maiúsculas)
- [ ] Ordenação textual, não numérica
- [ ] Bibliotecas de validação atualizadas para versão com suporte ao formato novo

Exemplos de correção:

```python
import re
def normaliza(c): return re.sub(r"[./\-\s]", "", c).upper()
```
```java
String norm = cnpj.replaceAll("[./\\-\\s]", "").toUpperCase();
boolean formato = norm.matches("[0-9A-Z]{12}[0-9]{2}");
int valor = norm.charAt(i) - 48; // vale para dígitos e letras
```
```go
norm := strings.ToUpper(regexp.MustCompile(`[./\-\s]`).ReplaceAllString(cnpj, ""))
valor := int(norm[i]) - 48
```

## Contratos e APIs
- [ ] OpenAPI/JSON Schema: `type: string`, `pattern: ^[0-9A-Z]{12}[0-9]{2}$`
- [ ] GraphQL: `String`/scalar próprio, não `Int`/`Float`
- [ ] Protobuf: `string`, não `int64`
- [ ] Clientes que serializam CNPJ como número corrigidos
- [ ] Mensagens de erro não dizem mais "somente números"

## Front-end e apps
- [ ] Máscara aceita letras nas 12 primeiras posições (ex.: `AA.AAA.AAA/AAAA-00` com A = [0-9A-Z])
- [ ] Converte para maiúsculas ao digitar
- [ ] `inputmode`/teclado não é só numérico
- [ ] `type="number"` não usado para CNPJ
- [ ] Validação do front igual à do back

## Integrações e arquivos
- [ ] NF-e/NFC-e/NFS-e/CT-e: leiautes e bibliotecas na versão que aceita o formato novo
- [ ] CNAB e layouts posicionais: campo de CNPJ tratado como alfanumérico na versão do banco
- [ ] Gateways de pagamento, bancos, ERPs, marketplaces: confirmar suporte e testar em homologação
- [ ] Importação/exportação CSV e Excel: coluna como texto (Excel converte para número e corta zeros)
- [ ] BI e relatórios: campo texto

## Testes
- [ ] Alfanumérico válido, com/sem máscara, minúsculo
- [ ] DV errado, DV com letra, tamanho errado, repetidos
- [ ] Numérico com zero à esquerda preservado
- [ ] Ida e volta API → banco → API sem alteração
