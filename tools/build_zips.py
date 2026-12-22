#!/usr/bin/env python3
"""Gera os .zip das skills para subir na Agensi (pasta da skill no topo do zip).

Roda o skill_lint antes e só empacota skills sem erro. Saída em dist/ (ignorada pelo git).

Uso (na raiz do repositório):
  python3 -I tools/build_zips.py                 # todas as skills
  python3 -I tools/build_zips.py flowbrief mei-assistente
  python3 -I tools/build_zips.py --json
"""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {"__pycache__", ".git", "node_modules", ".venv"}
SKIP_FILES = {".DS_Store"}


def skills(names):
    todas = sorted(p for p in ROOT.glob("plugins/*/skills/*") if (p / "SKILL.md").is_file())
    if not names:
        return todas, []
    por_nome = {p.name: p for p in todas}
    return [por_nome[n] for n in names if n in por_nome], [n for n in names if n not in por_nome]


def lint(paths):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/skill_lint.py"), "--json", *map(str, paths)],
                       capture_output=True, text=True)
    return json.loads(r.stdout)


def empacotar(skill, dist):
    destino = dist / f"{skill.name}.zip"
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(skill.rglob("*")):
            rel = f.relative_to(skill.parent)
            if f.is_dir() or SKIP_DIRS & set(rel.parts) or f.name in SKIP_FILES:
                continue
            z.write(f, rel.as_posix())
    return destino


def main(argv):
    as_json = "--json" in argv
    names = [a for a in argv if a != "--json"]
    alvo, faltando = skills(names)
    diags = [{"code": "ZIP001", "severity": "error", "subject": n, "message": "Skill não encontrada"} for n in faltando]
    rel = lint(alvo) if alvo else {"result": []}
    com_erro = {r["skill"] for r in rel["result"] if any(d["severity"] == "error" for d in r["diagnostics"])}
    for r in rel["result"]:
        for d in r["diagnostics"]:
            diags.append(dict(d, subject=f"{r['skill']}/{d['subject']}"))
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    feitos = [str(empacotar(s, dist).relative_to(ROOT)) for s in alvo if s.name not in com_erro]
    erros = sum(1 for d in diags if d["severity"] == "error")
    out = {"schemaVersion": 1, "tool": "build_zips", "ok": erros == 0,
           "summary": {"errors": erros, "warnings": sum(1 for d in diags if d["severity"] == "warning")},
           "result": {"zips": feitos, "skipped": sorted(com_erro)}, "diagnostics": diags}
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for d in diags:
            print(f"[{d['severity'][:4].upper()}] {d['code']} {d['subject']}: {d['message']}")
        print(f"{len(feitos)} zip(s) em dist/" + (f"; puladas por erro: {', '.join(sorted(com_erro))}" if com_erro else ""))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
