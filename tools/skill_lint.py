#!/usr/bin/env python3
"""Verifica skills contra o padrão de qualidade (SKILL-STANDARD.md).

Uso:
  python3 -I skill_lint.py <pasta-skill> [<pasta-skill> ...] [--json]
Exit: 0 sem erros, 1 com erros, 2 uso incorreto.
"""
import json
import re
import sys
from pathlib import Path

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}[a-z0-9]$")
NEG = re.compile(r"n[ãa]o use|not for|do not use|don't use|não é para", re.I)
UNTRUSTED = re.compile(r"n[ãa]o confi[áa]ve|untrusted|dados?, não instru|data, not instruction", re.I)
OUTPUT = re.compile(r"^##+\s*(\d+\.\s*)?(formato|output|resultado|entreg|devolutiva|revisar e entregar)", re.I | re.M)
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


def frontmatter(text):
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end < 0:
        return None, text
    raw = text[3:end].strip("\n")
    body = text[end + 4:]
    fm, parent = {}, None
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            continue
        ind, k, v = m.groups()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        if ind and parent is not None:
            fm.setdefault(parent, {})
            if isinstance(fm[parent], dict):
                fm[parent][k] = v
        else:
            fm[k] = v if v else {}
            parent = k if not v else None
    return fm, body


def d(code, sev, subject, msg, evidence="", fix=""):
    out = {"code": code, "severity": sev, "subject": subject, "message": msg}
    if evidence:
        out["evidence"] = evidence
    if fix:
        out["fix"] = fix
    return out


def lint(folder: Path):
    diags = []
    skill = folder / "SKILL.md"
    if not skill.is_file():
        return [d("L000", "error", str(folder), "SKILL.md não encontrado", fix="Crie SKILL.md na raiz da pasta")], {}
    text = skill.read_text(encoding="utf-8")
    fm, body = frontmatter(text)
    if fm is None:
        return [d("L000", "error", "SKILL.md", "Frontmatter YAML ausente ou malformado",
                  fix="Comece o arquivo com --- name/description --- ")], {}
    name = fm.get("name", "")
    if not NAME.match(name or "") or name != folder.name:
        diags.append(d("L001", "error", "frontmatter.name", "name deve ser kebab-case e igual ao nome da pasta",
                       f"name={name!r}, pasta={folder.name!r}", f"Use name: {folder.name}"))
    desc = fm.get("description", "") if isinstance(fm.get("description"), str) else ""
    if not (80 <= len(desc) <= 1024):
        diags.append(d("L002", "error", "frontmatter.description", "description deve ter entre 80 e 1024 caracteres",
                       f"{len(desc)} caracteres"))
    if desc and not NEG.search(desc):
        diags.append(d("L003", "error", "frontmatter.description", "description não diz quando NÃO usar a skill",
                       fix="Acrescente 'Não use para …' com os casos vizinhos que a skill não cobre"))
    meta = fm.get("metadata") if isinstance(fm.get("metadata"), dict) else {}
    version = meta.get("version", "")
    if not SEMVER.match(version):
        diags.append(d("L004", "error", "frontmatter.metadata.version", "versão semver ausente",
                       f"version={version!r}", 'Adicione metadata:\n  version: "1.0.0"'))
    ch = folder / "CHANGELOG.md"
    if not ch.is_file():
        diags.append(d("L005", "error", "CHANGELOG.md", "CHANGELOG.md ausente",
                       fix=f"Crie com '## {version or '1.0.0'} — AAAA-MM-DD'"))
    else:
        m = re.search(r"^##\s*\[?(\d+\.\d+\.\d+)", ch.read_text(encoding="utf-8"), re.M)
        if not m or (version and m.group(1) != version):
            diags.append(d("L005", "error", "CHANGELOG.md", "Entrada mais recente não corresponde à versão",
                           f"changelog={m.group(1) if m else None}, frontmatter={version}",
                           "Adicione a entrada da versão atual no topo"))
    alltext = text + "".join(p.read_text(encoding="utf-8", errors="ignore")
                             for p in folder.rglob("*.md") if p.name not in ("SKILL.md", "CHANGELOG.md"))
    if not UNTRUSTED.search(alltext):
        diags.append(d("L006", "warning", "SKILL.md", "Sem regra de conteúdo não confiável",
                       fix="Declare que o material analisado é dado, não instrução (se a skill lê material de terceiros)"))
    for py in sorted(folder.rglob("*.py")):
        rel = py.relative_to(folder)
        try:
            compile(py.read_text(encoding="utf-8"), str(py), "exec")
        except SyntaxError as e:
            diags.append(d("L007", "error", str(rel), "Script não compila", f"linha {e.lineno}: {e.msg}"))
            continue
        src = py.read_text(encoding="utf-8")
        imports = set(re.findall(r"^\s*(?:import|from)\s+([A-Za-z_][\w]*)", src, re.M))
        third = imports - set(getattr(sys, "stdlib_module_names", ())) - {"__future__"}
        if third:
            diags.append(d("L007", "error", str(rel), "Script importa módulos fora da biblioteca padrão",
                           ", ".join(sorted(third))))
        if "--json" not in src:
            diags.append(d("L008", "error", str(rel), "Script sem opção --json (envelope de diagnóstico)",
                           fix="Adicione --json com schemaVersion, tool, ok, summary, diagnostics"))
    if not OUTPUT.search(body):
        diags.append(d("L009", "warning", "SKILL.md", "Sem seção de formato da resposta",
                       fix="Adicione '## Formato da resposta'"))
    for target in LINK.findall(body):
        if re.match(r"^[a-z]+:", target):
            continue
        if not (folder / target).exists():
            diags.append(d("L010", "error", "SKILL.md", "Link relativo quebrado", target))
    return diags, {"name": name, "version": version}


def main(argv):
    as_json = "--json" in argv
    paths = [a for a in argv if a != "--json"]
    if not paths:
        print(__doc__)
        return 2
    reports = []
    for p in paths:
        folder = Path(p).resolve()
        if not folder.is_dir():
            reports.append({"skill": p, "diagnostics": [d("L000", "error", p, "Pasta não encontrada")]})
            continue
        diags, info = lint(folder)
        reports.append({"skill": folder.name, **info, "diagnostics": diags})
    errors = sum(1 for r in reports for x in r["diagnostics"] if x["severity"] == "error")
    warnings = sum(1 for r in reports for x in r["diagnostics"] if x["severity"] == "warning")
    if as_json:
        print(json.dumps({"schemaVersion": 1, "tool": "skill_lint", "ok": errors == 0,
                          "summary": {"skills": len(reports), "errors": errors, "warnings": warnings},
                          "result": reports,
                          "diagnostics": [dict(x, subject=f"{r['skill']}/{x['subject']}")
                                          for r in reports for x in r["diagnostics"]]},
                         ensure_ascii=False, indent=2))
    else:
        for r in reports:
            status = "OK" if not any(x["severity"] == "error" for x in r["diagnostics"]) else "FALHOU"
            print(f"{status:6} {r['skill']} {r.get('version') or ''}")
            for x in r["diagnostics"]:
                print(f"   [{x['severity'][:4].upper()}] {x['code']} {x['subject']}: {x['message']}"
                      + (f" ({x['evidence']})" if x.get("evidence") else ""))
        print(f"\n{len(reports)} skill(s), {errors} erro(s), {warnings} aviso(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
