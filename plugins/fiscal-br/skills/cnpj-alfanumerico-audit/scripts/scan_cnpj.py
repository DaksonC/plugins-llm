#!/usr/bin/env python3
"""Varredura de código para pontos que quebram com o CNPJ alfanumérico.

Só lê arquivos; não executa nada. Uso:

    python3 -I scan_cnpj.py <pasta-ou-arquivo> [...] [--json]

Procura, em linhas que falam de CNPJ (ou documento/inscrição de empresa), padrões
que assumem CNPJ só com números: tipos numéricos no banco, regex de dígitos,
remoção de não dígitos, conversão para número, máscaras numéricas, validações
antigas de DV e comparações que não normalizam maiúsculas.

Cada achado é um ponto para revisar, não um bug confirmado.
"""
import json
import os
import re
import sys

EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".kt", ".cs",
       ".go", ".rb", ".php", ".sql", ".prisma", ".graphql", ".gql", ".proto", ".json",
       ".yaml", ".yml", ".xml", ".xsd", ".html", ".vue", ".svelte", ".dart", ".swift",
       ".pas", ".dpr", ".rs", ".scala", ".ex", ".exs", ".cbl", ".cob", ".abap"}
SKIP = {".git", "node_modules", "vendor", "dist", "build", "target", "__pycache__",
        ".venv", "venv", ".next", "coverage"}

# Contexto: a linha (ou a vizinha) fala de CNPJ / documento de empresa
CTX = re.compile(r"(?i)cnpj|cpf_?cnpj|cpfcnpj|nr_?doc|num_?doc|documento|tax_?id|taxid|federal_?id|inscricao")

RULES = [
    ("banco: tipo numérico", "alta",
     r"(?i)\b(bigint|int8|int4|integer|numeric\s*\(\s*1[45]|decimal\s*\(\s*1[45]|number\s*\(\s*1[45]|long|int64|Int64|BigInteger)\b"),
    ("regex só dígitos", "alta",
     r"(\\d\{14\}|\[0-9\]\{14\}|\\d\{2\}\\?\.?\\d\{3\}|\\d\{8\}|\[0-9\]\{2\}\\?\.?\[0-9\]\{3\})"),
    ("remove não dígitos", "alta",
     r"(?i)(replace(All)?\s*\(\s*/\\D/g|replace(All)?\(\s*['\"]\\D|re\.sub\(\s*r?['\"](\\D|\[\^0-9\]|\[\^\\d\])|\[\^0-9\]|\[\^\\d\]|onlyDigits|only_digits|somenteNumeros|apenasNumeros|soNumeros|strip_non_digits|digits_only|preg_replace\(\s*['\"]/\\D)"),
    ("conversão para número", "alta",
     r"(?i)(parseInt\s*\(|parseFloat\s*\(|Number\s*\(|BigInt\s*\(|\bint\s*\(|Long\.parseLong|Long\.valueOf|Integer\.parseInt|strconv\.(Atoi|ParseInt|ParseUint)|to_i\b|\(int\)|intval\s*\(|Convert\.ToInt64|long\.Parse|Int64\.Parse|\.toLong\(\)|\.toInt\(\))"),
    ("checagem isdigit/numérico", "alta",
     r"(?i)(isdigit\(\)|isnumeric\(\)|isdecimal\(\)|is_numeric\s*\(|ctype_digit|Character\.isDigit|unicode\.IsDigit|isNaN\s*\(|matches\(\s*\"\\\\d|\.All\(char\.IsDigit\)|all\(c\.isdigit)"),
    ("máscara numérica", "media",
     r"(99\.999\.999/9999-99|00\.000\.000/0000-00|##\.###\.###/####-##|999\.999\.999/9999-99)"),
    ("teclado/entrada numérica", "media",
     r"(?i)(inputmode\s*=\s*[\"']?numeric|keyboardType\s*[:=]\s*[\"']?(number|numeric|phone)|type\s*=\s*[\"']number[\"']|TextInputType\.number)"),
    ("zeros à esquerda / formatação numérica", "media",
     r"(?i)(padStart\s*\(\s*14|zfill\s*\(\s*14|str_pad\s*\([^)]*14|%014d|PadLeft\s*\(\s*14|lpad\s*\([^)]*14|format\s*\(\s*[\"']%014)"),
    ("tamanho/limite numérico", "baixa",
     r"(?i)(maxlength\s*=\s*[\"']?14|max_length\s*=\s*14|length\s*(==|===)\s*14|len\([^)]*\)\s*==\s*14|\.length\s*!==?\s*14)"),
    ("comparação sem normalizar", "baixa",
     r"(?i)(cnpj\w*\s*(==|===|!=|!==|\.equals\()\s*\w+)"),
    ("DV antigo (pesos módulo 11)", "media",
     r"(5\s*,\s*4\s*,\s*3\s*,\s*2\s*,\s*9\s*,\s*8\s*,\s*7\s*,\s*6\s*,\s*5\s*,\s*4\s*,\s*3\s*,\s*2|6\s*,\s*5\s*,\s*4\s*,\s*3\s*,\s*2\s*,\s*9\s*,\s*8)"),
]
RULES = [(n, s, re.compile(p)) for n, s, p in RULES]
ORDER = {"alta": 0, "media": 1, "baixa": 2}
# Regras com muito ruído: o CNPJ precisa aparecer na própria linha
SAME_LINE = {"conversão para número", "checagem isdigit/numérico", "comparação sem normalizar",
             "tamanho/limite numérico"}


def files(targets):
    for t in targets:
        if os.path.isfile(t):
            yield t
            continue
        for root, dirs, names in os.walk(t):
            dirs[:] = [d for d in dirs if d not in SKIP]
            for n in names:
                if os.path.splitext(n)[1].lower() in EXT:
                    yield os.path.join(root, n)


def scan(path):
    try:
        if os.path.getsize(path) > 2_000_000:
            return []
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    out = []
    for i, line in enumerate(lines):
        window = " ".join(lines[max(0, i - 2): i + 3])
        if not CTX.search(window):
            continue
        for name, sev, rx in RULES:
            if name == "DV antigo (pesos módulo 11)":
                hit = rx.search(line)
                if hit and "48" not in window and "ord(" not in window and "charCodeAt" not in window and "codePointAt" not in window:
                    pass
                else:
                    continue
            elif not rx.search(line):
                continue
            elif name in SAME_LINE and not CTX.search(line):
                continue
            snippet = line.strip()
            out.append({"arquivo": path, "linha": i + 1, "tipo": name, "severidade": sev,
                        "trecho": snippet[:157] + "..." if len(snippet) > 160 else snippet})
    return out


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


def main(argv):
    as_json = "--json" in argv
    targets = [a for a in argv if a != "--json"]
    if not targets:
        print(__doc__)
        return 2
    found = []
    for p in files(targets):
        found.extend(scan(p))
    found.sort(key=lambda a: (ORDER[a["severidade"]], a["tipo"], a["arquivo"], a["linha"]))
    if as_json:
        codes = {name: f"CNPJ{i:03d}" for i, (name, _sev, _rx) in enumerate(RULES, 1)}
        diags = [{"code": codes.get(a["tipo"], "CNPJ099"), "severity": {"alta": "error", "media": "warning", "baixa": "info"}[a["severidade"]],
                  "subject": f"{a['arquivo']}:{a['linha']}", "message": a["tipo"], "evidence": a["trecho"],
                  "fix": "Trate CNPJ como texto de 14 caracteres [0-9A-Z] e use o DV alfanumérico (ver checklist.md)"}
                 for a in found]
        out = _envelope("scan_cnpj", diags, {"findings": len(found)})
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 1 if not out["ok"] else 0
    if not found:
        print("Nenhum ponto encontrado. Revise também integrações, planilhas e serviços externos.")
        return 0
    count = {}
    for a in found:
        count[a["severidade"]] = count.get(a["severidade"], 0) + 1
    print("Resumo: " + ", ".join(f"{k}={count[k]}" for k in sorted(count, key=ORDER.get)))
    for a in found:
        print(f"[{a['severidade'].upper():5}] {a['tipo']:38} {a['arquivo']}:{a['linha']}  {a['trecho']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
