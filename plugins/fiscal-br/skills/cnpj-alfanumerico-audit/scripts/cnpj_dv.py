#!/usr/bin/env python3
"""Cálculo e validação do DV do CNPJ (numérico e alfanumérico).

Uso:
    python3 -I cnpj_dv.py valida 12.ABC.345/01DE-35
    python3 -I cnpj_dv.py dv 12ABC34501DE
    python3 -I cnpj_dv.py teste
    (acrescente --json em valida/dv para o envelope de diagnóstico)

Regra (Receita Federal): os 12 primeiros caracteres podem ser 0-9 ou A-Z;
os 2 últimos (DV) são numéricos. Cada caractere vale (código ASCII - 48):
'0'..'9' -> 0..9, 'A' -> 17 ... 'Z' -> 42. Módulo 11 com os pesos de sempre.
"""
import re
import json
import sys

PESOS_DV1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
PESOS_DV2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
BASE = re.compile(r"^[0-9A-Z]{12}$")
COMPLETO = re.compile(r"^[0-9A-Z]{12}[0-9]{2}$")


def normaliza(cnpj: str) -> str:
    """Remove só a pontuação de máscara e põe em maiúsculas. Não remove letras."""
    return re.sub(r"[./\-\s]", "", cnpj).upper()


def _digito(valores, pesos):
    resto = sum(v * p for v, p in zip(valores, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def calcula_dv(base: str) -> str:
    base = normaliza(base)
    if not BASE.match(base):
        raise ValueError("base deve ter 12 caracteres [0-9A-Z]")
    valores = [ord(c) - 48 for c in base]
    d1 = _digito(valores, PESOS_DV1)
    d2 = _digito(valores + [d1], PESOS_DV2)
    return f"{d1}{d2}"


def valida(cnpj: str) -> bool:
    c = normaliza(cnpj)
    if not COMPLETO.match(c) or c == c[0] * 14:
        return False
    return calcula_dv(c[:12]) == c[12:]


def formata(cnpj: str) -> str:
    c = normaliza(cnpj)
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def _teste():
    casos = {
        "12.ABC.345/01DE-35": True,   # exemplo da Receita Federal
        "11.222.333/0001-81": True,   # numérico clássico
        "12abc34501de35": True,       # minúsculas normalizadas
        "12.ABC.345/01DE-36": False,  # DV errado
        "00.000.000/0000-00": False,  # repetido
        "12.ABC.345/01DE-3A": False,  # DV com letra
    }
    ok = True
    for c, esperado in casos.items():
        r = valida(c)
        ok &= r == esperado
        print(f"{'ok ' if r == esperado else 'ERRO'} {c} -> {r}")
    return 0 if ok else 1


def _json_main(a):
    cmd, val = (a + ["", ""])[:2]
    if cmd == "dv" and val:
        try:
            return _envelope("cnpj_dv", [], {"input": val, "dv": calcula_dv(val)}), 0
        except Exception as ex:  # entrada inválida
            return _envelope("cnpj_dv", [{"code": "DV001", "severity": "error", "subject": val,
                                          "message": "Base inválida para cálculo do DV", "evidence": str(ex)[:120],
                                          "fix": "Informe os 12 primeiros caracteres [0-9A-Z]"}]), 1
    if cmd == "valida" and val:
        ok = valida(val)
        diags = [] if ok else [{"code": "DV002", "severity": "error", "subject": val, "message": "CNPJ inválido",
                                "fix": "Confira os 12 caracteres da base e recalcule o DV com 'dv'"}]
        return _envelope("cnpj_dv", diags, {"input": val, "valid": ok}), 0 if ok else 1
    return None, 2


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--json" in a:
        a = [x for x in a if x != "--json"]
        out, code = _json_main(a)
        if out is None:
            print(__doc__)
        else:
            print(json.dumps(out, ensure_ascii=False, indent=2))
        sys.exit(code)
    if not a:
        print(__doc__)
        sys.exit(2)
    if a[0] == "teste":
        sys.exit(_teste())
    if a[0] == "dv" and len(a) > 1:
        print(calcula_dv(a[1]))
    elif a[0] == "valida" and len(a) > 1:
        print("válido" if valida(a[1]) else "inválido")
    else:
        print(__doc__)
        sys.exit(2)
