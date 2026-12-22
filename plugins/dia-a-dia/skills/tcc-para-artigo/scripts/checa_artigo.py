#!/usr/bin/env python3
"""Checagem rápida de um artigo/TCC em .docx, .md ou .txt (só lê o arquivo).

Uso:
    python3 -I checa_artigo.py artigo.docx [--json] [--limite-palavras 8000]

Confere:
- citações autor-data no texto × lista de REFERÊNCIAS (falta referência / referência não citada);
- citações no padrão antigo, com sobrenome todo em maiúsculas dentro dos parênteses,
  ex.: (SILVA, 2020) — a ABNT NBR 10520:2023 usa (Silva, 2020);
- tamanho do resumo (artigos de periódico: 100 a 250 palavras, ABNT NBR 6028:2021);
- número de palavras-chave e total de palavras do texto.
É uma ajuda: a revista e a norma prevalecem. Revise cada apontamento.
"""
import json
import re
import sys
import unicodedata
import zipfile


def ler(path):
    if path.lower().endswith(".docx"):
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        xml = re.sub(r"<w:tab/>", "\t", xml)
        txt = re.sub(r"<[^>]+>", "", xml)
        return (txt.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
                   .replace("&quot;", '"').replace("&apos;", "'"))
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def secao(txt, titulos, fim):
    rx = re.compile(r"^\s*(?:\d+(?:\.\d+)*\s*)?(" + "|".join(titulos) + r")\s*:?\s*$", re.I | re.M)
    m = rx.search(txt)
    if not m:
        return None, None
    resto = txt[m.end():]
    f = re.compile(r"^\s*(?:\d+(?:\.\d+)*\s*)?(" + "|".join(fim) + r")\b", re.I | re.M).search(resto)
    return m.start(), resto[: f.start()] if f else resto


AUTOR = r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'\-]+(?:\s+(?:et al\.|e|&)\s*[A-ZÀ-Ý]?[A-Za-zÀ-ÿ'\-]*)?"
CIT_PAR = re.compile(r"\(([^()]*?\b(?:19|20)\d{2}[a-z]?[^()]*?)\)")
CIT_NARR = re.compile(r"\b([A-ZÀ-Ý][a-zà-ÿ'\-]+)(?:\s+(?:et al\.|e\s+[A-ZÀ-Ý][a-zà-ÿ'\-]+))?\s+\(((?:19|20)\d{2}[a-z]?)")


def citacoes(corpo):
    achadas = []
    antigas = []
    for m in CIT_PAR.finditer(corpo):
        pendentes = []  # coautores separados por ";" antes do ano: (Lima; Costa, 2021)
        for parte in m.group(1).split(";"):
            pm = re.match(r"\s*(?:cf\.\s*|apud\s*)?([^,]+?),\s*((?:19|20)\d{2}[a-z]?)", parte)
            if not pm:
                nome = parte.strip()
                if nome and re.match(r"[A-ZÀ-Ý]", nome):
                    pendentes.append(nome)
                continue
            autor = (pendentes[0] if pendentes else pm.group(1)).strip()
            pendentes = []
            if autor.isupper() and len(re.sub(r"[^A-ZÀ-Ý]", "", autor)) > 4 and " " not in autor:
                antigas.append(f"({autor}, {pm.group(2)})")
            achadas.append((autor.split()[0], pm.group(2)))
    for m in CIT_NARR.finditer(corpo):
        achadas.append((m.group(1), m.group(2)))
    return achadas, antigas


def main(argv):
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    limite = int(argv[argv.index("--limite-palavras") + 1]) if "--limite-palavras" in argv else None
    txt = ler(path)
    ini_ref, refs = secao(txt, ["REFERÊNCIAS", "REFERENCIAS", "Referências", "Referencias", "REFERENCES", "References"],
                          ["APÊNDICE", "ANEXO", "APPENDIX"])
    corpo = txt[:ini_ref] if ini_ref is not None else txt
    _, resumo = secao(txt, ["RESUMO", "Resumo"], ["Palavras-chave", "PALAVRAS-CHAVE", "ABSTRACT", "Abstract"])
    kw = re.search(r"Palavras-chave\s*:\s*(.+)", txt, re.I)
    diags, info, linhas = [], {"file": path}, []

    def add(code, sev, subject, msg, evidence="", fix=""):
        d = {"code": code, "severity": sev, "subject": subject, "message": msg}
        if evidence:
            d["evidence"] = evidence
        if fix:
            d["fix"] = fix
        diags.append(d)

    total = len(re.findall(r"\b\w+\b", corpo))
    info["words"] = total
    linhas.append(f"Palavras (sem referências): {total}" + (f"  |  limite: {limite}" if limite else ""))
    if limite and total > limite:
        add("ART001", "warning", "texto", f"acima do limite em {total - limite} palavras", f"{total} > {limite}",
            "Corte repetições, detalhes de implementação e revisão de literatura longa")
    if resumo is not None:
        n = len(re.findall(r"\b\w+\b", resumo))
        info["abstract_words"] = n
        ok = 100 <= n <= 250
        linhas.append(f"Resumo: {n} palavras — " + ("ok" if ok else "fora de 100–250 (NBR 6028:2021 para artigos; confira a regra da revista)"))
        if not ok:
            add("ART002", "warning", "resumo", "resumo fora de 100–250 palavras", f"{n} palavras",
                "Ajuste para a faixa da NBR 6028:2021 ou para a regra da revista")
    else:
        add("ART003", "warning", "resumo", "seção RESUMO não encontrada", fix="Inclua o resumo com o título RESUMO")
    if kw:
        n = len([k for k in kw.group(1).rstrip(" .").split(";") if k.strip()])
        info["keywords"] = n
        linhas.append(f"Palavras-chave: {n} (separadas por ponto e vírgula; confira quantas a revista pede)")
    cits, antigas = citacoes(corpo)
    if antigas:
        add("ART004", "warning", "citações", f"{len(antigas)} citação(ões) no padrão antigo (sobrenome em maiúsculas)",
            ", ".join(sorted(set(antigas))[:10]),
            "NBR 10520:2023: (Silva, 2020). Siglas de entidades continuam em maiúsculas (ex.: ABNT, IBGE)")
    if refs is None:
        add("ART005", "warning", "referências", "seção REFERÊNCIAS não encontrada; checagem cruzada não feita")
    else:
        ref_txt = sem_acento(refs)
        ref_lin = [l.strip() for l in refs.splitlines() if l.strip()]
        faltando = sorted({f"{a} ({y})" for a, y in cits
                           if not (sem_acento(a) in ref_txt and y[:4] in ref_txt)})
        citados = {(sem_acento(a), y[:4]) for a, y in cits}
        for l in ref_lin:
            m = re.match(r"([A-ZÀ-Ýa-zà-ÿ'\-]+)", l)
            ano = re.search(r"\b(19|20)\d{2}\b", l)
            if not m or not ano:
                continue
            chave = (sem_acento(m.group(1)), ano.group(0))
            if chave not in citados and not any(chave[0] == c[0] for c in citados):
                add("ART007", "warning", "referências", "referência possivelmente não citada", l[:90],
                    "Cite no texto ou remova da lista")
        for f in faltando:
            add("ART006", "error", "citações", "citado sem referência", f, "Inclua a referência completa (NBR 6023:2018)")
        info.update({"citations": len(cits), "references": len(ref_lin)})
        linhas.append(f"Citações encontradas no texto: {len(cits)}  |  referências listadas: {len(ref_lin)}")
    errs = any(d["severity"] == "error" for d in diags)
    if as_json:
        print(json.dumps(_envelope("checa_artigo", diags, info), ensure_ascii=False, indent=2))
        return 1 if errs else 0
    print(f"Arquivo: {path}")
    for l in linhas:
        print(l)
    for d in sorted(diags, key=lambda d: d["severity"] != "error"):
        tag = "[ERRO ]" if d["severity"] == "error" else "[AVISO]"
        print(f"{tag} {d['message']}" + (f": {d['evidence']}" if d.get("evidence") else ""))
    if not diags:
        print("Citações e referências consistentes nesta checagem.")
    return 1 if errs else 0


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
