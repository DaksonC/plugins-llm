#!/usr/bin/env python3
"""Exemplo de script no padrão: só biblioteca padrão, --json com envelope, exit 0/1/2.

Uso:
  python3 -I exemplo.py ARQUIVO [--json]
"""
import json
import sys


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


def checar(linhas):
    diags = []
    for n, linha in enumerate(linhas, 1):
        if linha != linha.rstrip():
            diags.append({"code": "EX001", "severity": "warning", "subject": f"linha {n}",
                          "message": "Espaço no fim da linha", "fix": "Remova os espaços finais"})
    return diags


def main(argv):
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        linhas = open(args[0], encoding="utf-8").read().splitlines()
    except OSError as ex:
        out = _envelope("exemplo", [{"code": "EX000", "severity": "error", "subject": args[0],
                                      "message": "Arquivo ilegível", "evidence": str(ex)}])
        print(json.dumps(out, ensure_ascii=False, indent=2) if as_json else out["diagnostics"][0]["message"])
        return 2
    diags = checar(linhas)
    out = _envelope("exemplo", diags, {"lines": len(linhas)})
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for d in diags:
            print(f"[{d['severity'].upper()}] {d['code']} {d['subject']}: {d['message']}")
        print("OK" if out["ok"] else "FALHOU")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
