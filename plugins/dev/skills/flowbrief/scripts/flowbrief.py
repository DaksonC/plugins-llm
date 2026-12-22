#!/usr/bin/env python3
"""FlowBrief — um modelo de fluxo, uma página para cada público (negócio, fluxo, QA, técnico).

Comandos:
  flowbrief.py template [--lang pt-BR|en]              modelo inicial (JSON) na saída padrão
  flowbrief.py validate MODEL.json [--repo-root DIR] [--json]
  flowbrief.py render   MODEL.json -o SAIDA.html [--repo-root DIR] [--view all|business|tech] [--json]
  flowbrief.py scenarios MODEL.json [--format md|gherkin|csv] [--json]
  flowbrief.py import-mermaid FLOW.mmd [--title T]     converte flowchart Mermaid simples em modelo

Só biblioteca padrão. Exit: 0 ok, 1 erros no modelo, 2 uso incorreto/arquivo ilegível.
O render é fail-closed: com erro de validação não sobrescreve a saída existente.
"""
import argparse
import html
import json
import os
import re
import sys
import tempfile
from collections import defaultdict, deque
from pathlib import Path

VERSION = "1.0.0"
NODE_TYPES = {"start", "end", "actor", "ui", "service", "db", "queue", "external", "step", "decision"}
EDGE_KINDS = {"main", "alt", "failure", "async"}
LEVELS_P = {"baixa", "média", "media", "alta", "low", "medium", "high"}
LEVELS_I = {"baixo", "médio", "medio", "alto", "low", "medium", "high"}
LVL = {"baixa": 0, "baixo": 0, "low": 0, "média": 1, "media": 1, "médio": 1, "medio": 1, "medium": 1,
       "alta": 2, "alto": 2, "high": 2}
EVID = re.compile(r"^(?P<path>[^:\s]+):(?P<a>\d+)(?:-(?P<b>\d+))?$")
NW, NH, GX, GY, PAD = 184, 64, 150, 44, 40
TB_GX, TB_GY = 48, 84  # espaçamento no layout vertical

T = {
    "pt-BR": {
        "business": "Negócio", "flow": "Fluxo", "qa": "QA", "tech": "Técnico",
        "summary": "Resumo", "problem": "Problema", "impact": "Impacto esperado", "decisions": "Decisões",
        "risks": "Riscos", "metrics": "Métricas de sucesso", "timeline": "Cronograma", "costs": "Custos",
        "questions": "Perguntas em aberto", "happy": "Caminho principal em linguagem simples",
        "decision": "Decisão", "owner": "Responsável", "due": "Prazo", "status": "Status",
        "risk": "Risco", "prob": "Probabilidade", "imp": "Impacto", "mitig": "Mitigação",
        "metric": "Métrica", "target": "Meta", "current": "Atual", "phase": "Fase", "when": "Quando",
        "item": "Item", "value": "Valor", "matrix": "Matriz de risco", "low": "Baixo", "mid": "Médio", "high": "Alto",
        "scenarios": "Cenários de teste", "coverage": "Cobertura de transições", "type": "Tipo",
        "steps": "Passos", "expected": "Resultado esperado", "happy_t": "Feliz", "alt_t": "Alternativo",
        "fail_t": "Falha", "extra_t": "Manual", "test_data": "Dados de teste", "oos": "Fora do escopo",
        "components": "Componentes", "transitions": "Transições", "evidence": "Evidência", "detail": "Detalhe",
        "kind": "Tipo", "condition": "Condição", "failures": "Caminhos de falha", "nfr": "Requisitos não funcionais",
        "notes": "Notas técnicas", "diagnostics": "Diagnósticos da validação", "none": "Nada registrado.",
        "copy_exec": "Copiar resumo (Markdown)", "copy_g": "Copiar Gherkin", "copy_csv": "Copiar CSV",
        "export_svg": "Baixar SVG", "export_png": "Baixar PNG", "theme": "Tema", "print": "Imprimir",
        "legend": "Legenda", "l_main": "principal", "l_alt": "alternativo", "l_fail": "falha", "l_async": "assíncrono",
        "show": "Mostrar", "click_node": "Clique em um elemento para ver detalhes.", "in": "Entradas", "out": "Saídas",
        "given": "Dado", "whenk": "Quando", "then": "Então", "and": "E", "feature": "Funcionalidade",
        "scenario": "Cenário", "highlight": "Ver no fluxo", "copied": "Copiado!", "generated": "Gerado por FlowBrief",
        "sources": "Fontes", "open": "aberto", "zoom100": "Tamanho real", "zoomfit": "Ajustar à tela",
    },
    "en": {
        "business": "Business", "flow": "Flow", "qa": "QA", "tech": "Technical",
        "summary": "Summary", "problem": "Problem", "impact": "Expected impact", "decisions": "Decisions",
        "risks": "Risks", "metrics": "Success metrics", "timeline": "Timeline", "costs": "Costs",
        "questions": "Open questions", "happy": "Main path in plain words",
        "decision": "Decision", "owner": "Owner", "due": "Due", "status": "Status",
        "risk": "Risk", "prob": "Probability", "imp": "Impact", "mitig": "Mitigation",
        "metric": "Metric", "target": "Target", "current": "Current", "phase": "Phase", "when": "When",
        "item": "Item", "value": "Value", "matrix": "Risk matrix", "low": "Low", "mid": "Medium", "high": "High",
        "scenarios": "Test scenarios", "coverage": "Transition coverage", "type": "Type",
        "steps": "Steps", "expected": "Expected result", "happy_t": "Happy", "alt_t": "Alternative",
        "fail_t": "Failure", "extra_t": "Manual", "test_data": "Test data", "oos": "Out of scope",
        "components": "Components", "transitions": "Transitions", "evidence": "Evidence", "detail": "Detail",
        "kind": "Kind", "condition": "Condition", "failures": "Failure paths", "nfr": "Non-functional requirements",
        "notes": "Technical notes", "diagnostics": "Validation diagnostics", "none": "Nothing recorded.",
        "copy_exec": "Copy summary (Markdown)", "copy_g": "Copy Gherkin", "copy_csv": "Copy CSV",
        "export_svg": "Download SVG", "export_png": "Download PNG", "theme": "Theme", "print": "Print",
        "legend": "Legend", "l_main": "main", "l_alt": "alternative", "l_fail": "failure", "l_async": "async",
        "show": "Show", "click_node": "Click an element to see details.", "in": "Incoming", "out": "Outgoing",
        "given": "Given", "whenk": "When", "then": "Then", "and": "And", "feature": "Feature",
        "scenario": "Scenario", "highlight": "Show in flow", "copied": "Copied!", "generated": "Generated by FlowBrief",
        "sources": "Sources", "open": "open", "zoom100": "Actual size", "zoomfit": "Fit to screen",
    },
}


# ---------------------------------------------------------------- diagnostics
def diag(code, sev, subject, message, evidence="", fix=""):
    d = {"code": code, "severity": sev, "subject": subject, "message": message}
    if evidence:
        d["evidence"] = evidence
    if fix:
        d["fix"] = fix
    return d


def envelope(tool, diags, result=None):
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as ex:
        raise SystemExit(json.dumps(envelope("flowbrief", [diag("FL000", "error", str(path), "Modelo ilegível",
                                                                  str(ex)[:200])]), ensure_ascii=False)) from None


def as_list(v):
    return v if isinstance(v, list) else []


# ---------------------------------------------------------------- graph
class Graph:
    def __init__(self, m):
        self.nodes = [n for n in as_list(m.get("nodes")) if isinstance(n, dict) and n.get("id")]
        self.byid = {}
        for n in self.nodes:
            self.byid.setdefault(str(n["id"]), n)
        self.edges = [e for e in as_list(m.get("edges")) if isinstance(e, dict)
                      and str(e.get("from")) in self.byid and str(e.get("to")) in self.byid]
        for i, e in enumerate(self.edges):
            e.setdefault("kind", "main")
            e["_i"] = i
        self.out = defaultdict(list)
        self.inc = defaultdict(list)
        for e in self.edges:
            self.out[str(e["from"])].append(e)
            self.inc[str(e["to"])].append(e)
        ids = list(self.byid)
        starts = [i for i in ids if self.byid[i].get("type") == "start"]
        self.entries = starts or [i for i in ids if not self.inc[i]] or ids[:1]

    def reachable(self):
        seen, q = set(self.entries), deque(self.entries)
        while q:
            u = q.popleft()
            for e in self.out[u]:
                v = str(e["to"])
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        return seen

    def back_edges(self):
        color, back = {}, set()
        order = list(self.entries) + [i for i in self.byid if i not in self.entries]
        for root in order:
            if root in color:
                continue
            stack = [(root, iter(self.out[root]))]
            color[root] = 1
            while stack:
                u, it = stack[-1]
                nxt = next(it, None)
                if nxt is None:
                    color[u] = 2
                    stack.pop()
                    continue
                v = str(nxt["to"])
                if color.get(v) == 1:
                    back.add(nxt["_i"])
                elif v not in color:
                    color[v] = 1
                    stack.append((v, iter(self.out[v])))
        return back


# ---------------------------------------------------------------- validation
def validate(m, repo_root=None):
    ds = []
    if not isinstance(m, dict):
        return [diag("FL000", "error", "modelo", "O modelo deve ser um objeto JSON")]
    if m.get("schemaVersion") != 1:
        ds.append(diag("FL001", "error", "schemaVersion", "schemaVersion deve ser 1", repr(m.get("schemaVersion")),
                       'Use "schemaVersion": 1'))
    meta = m.get("meta") if isinstance(m.get("meta"), dict) else {}
    if not str(meta.get("title", "")).strip():
        ds.append(diag("FL001", "error", "meta.title", "Título ausente", fix="Preencha meta.title"))
    nodes = as_list(m.get("nodes"))
    if not nodes:
        ds.append(diag("FL004", "error", "nodes", "Nenhum nó no modelo"))
        return ds
    seen = set()
    for i, n in enumerate(nodes):
        if not isinstance(n, dict) or not str(n.get("id", "")).strip():
            ds.append(diag("FL012", "error", f"nodes[{i}]", "Nó sem id"))
            continue
        nid = str(n["id"])
        if nid in seen:
            ds.append(diag("FL002", "error", f"nó {nid}", "id duplicado", fix="Use ids únicos"))
        seen.add(nid)
        if n.get("type", "step") not in NODE_TYPES:
            ds.append(diag("FL012", "error", f"nó {nid}", "Tipo de nó inválido", repr(n.get("type")),
                           "Use um de: " + ", ".join(sorted(NODE_TYPES))))
        label = str(n.get("label", ""))
        if not label.strip():
            ds.append(diag("FL012", "error", f"nó {nid}", "Nó sem label"))
        elif len(label) > 40:
            ds.append(diag("FL009", "warning", f"nó {nid}", "Label longo demais para o diagrama",
                           f"{len(label)} caracteres", "Encurte para até 40 e mova o resto para sublabel ou detail"))
        if len(str(n.get("sublabel", ""))) > 48:
            ds.append(diag("FL009", "warning", f"nó {nid}", "Sublabel longo demais", fix="Até 48 caracteres; use detail"))
    if len(nodes) > 40:
        ds.append(diag("FL013", "warning", "nodes", "Diagrama grande demais para leitura",
                       f"{len(nodes)} nós", "Divida em visões (ex.: um modelo por subfluxo)"))
    for i, e in enumerate(as_list(m.get("edges"))):
        if not isinstance(e, dict):
            ds.append(diag("FL012", "error", f"edges[{i}]", "Transição inválida"))
            continue
        for end in ("from", "to"):
            if str(e.get(end)) not in seen:
                ds.append(diag("FL003", "error", f"edges[{i}].{end}", "Transição aponta para nó inexistente",
                               repr(e.get(end)), "Corrija o id ou crie o nó"))
        if e.get("kind", "main") not in EDGE_KINDS:
            ds.append(diag("FL012", "error", f"edges[{i}]", "kind inválido", repr(e.get("kind")),
                           "Use main, alt, failure ou async"))
    g = Graph(m)
    reach = g.reachable()
    for nid in g.byid:
        if nid not in reach:
            ds.append(diag("FL005", "warning", f"nó {nid}", "Nó inalcançável a partir do início",
                           fix="Ligue-o ao fluxo ou remova"))
    for nid, n in g.byid.items():
        outs = g.out[nid]
        t = n.get("type", "step")
        if t == "decision" and len(outs) < 2:
            ds.append(diag("FL006", "error", f"nó {nid}", "Decisão com menos de 2 saídas", f"{len(outs)} saída(s)",
                           "Adicione a saída do 'não' (geralmente alt ou failure)"))
        if t == "decision":
            for e in outs:
                if not (e.get("label") or e.get("condition")):
                    ds.append(diag("FL006", "warning", f"{nid}->{e['to']}", "Saída de decisão sem condição",
                                   fix="Preencha label ou condition (ex.: 'aprovado', 'saldo insuficiente')"))
        if not outs and t in {"step", "decision", "ui", "start"}:
            ds.append(diag("FL007", "warning", f"nó {nid}", "Beco sem saída: etapa sem próxima transição",
                           fix="Ligue a um nó de fim (type end) ou à etapa seguinte"))
    if g.edges and not any(e.get("kind") == "failure" for e in g.edges):
        ds.append(diag("FL008", "warning", "edges", "Fluxo sem nenhum caminho de falha",
                       fix="Mostre o que acontece quando algo dá errado (kind: failure)"))
    biz = m.get("business") if isinstance(m.get("business"), dict) else {}
    if not str(biz.get("summary", "")).strip():
        ds.append(diag("FL010", "warning", "business.summary", "Sem resumo para o time de negócio",
                       fix="Escreva 2-3 frases: o que é, por que importa, qual decisão se espera"))
    for i, r in enumerate(as_list(biz.get("risks"))):
        if not isinstance(r, dict):
            continue
        p, im = str(r.get("probability", "")).lower(), str(r.get("impact", "")).lower()
        if p not in LEVELS_P or im not in LEVELS_I:
            ds.append(diag("FL011", "error", f"business.risks[{i}]", "probability/impact fora da escala",
                           f"probability={p!r}, impact={im!r}", "Use baixa/média/alta e baixo/médio/alto"))
        if not r.get("mitigation"):
            ds.append(diag("FL011", "warning", f"business.risks[{i}]", "Risco sem mitigação"))
    root = Path(repo_root).resolve() if repo_root else None
    items = [(f"nó {n.get('id')}", n.get("evidence")) for n in g.nodes] + \
            [(f"{e['from']}->{e['to']}", e.get("evidence")) for e in g.edges]
    for subj, ev in items:
        for ref in ([ev] if isinstance(ev, str) else as_list(ev)):
            mt = EVID.match(str(ref))
            if not mt:
                ds.append(diag("FL014", "warning", subj, "Evidência fora do formato caminho:linha", repr(ref),
                               "Use src/arquivo.ts:42 ou src/arquivo.ts:40-58"))
                continue
            if root:
                f = (root / mt["path"]).resolve()
                if root not in f.parents and f != root or not f.is_file():
                    ds.append(diag("FL015", "error", subj, "Arquivo da evidência não existe no repositório", ref,
                                   "Corrija o caminho ou remova a evidência"))
                    continue
                total = sum(1 for _ in f.open(encoding="utf-8", errors="ignore"))
                hi = int(mt["b"] or mt["a"])
                if int(mt["a"]) < 1 or hi > total or int(mt["a"]) > hi:
                    ds.append(diag("FL015", "error", subj, "Linhas da evidência fora do arquivo",
                                   f"{ref} (arquivo tem {total} linhas)", "Releia o arquivo e corrija as linhas"))
    return ds


# ---------------------------------------------------------------- QA scenarios
def scenarios(m, g=None):
    g = g or Graph(m)
    back = g.back_edges()
    sinks = {i for i in g.byid if not [e for e in g.out[i] if e["_i"] not in back]}
    paths = []

    def dfs(u, path, used, visited):
        if len(paths) >= 200:
            return
        fwd = [e for e in g.out[u] if e["_i"] not in back]
        if u in sinks or not fwd:
            paths.append(list(path))
            return
        for e in fwd:
            v = str(e["to"])
            if v in visited or len(path) > 30:
                continue
            path.append(e)
            visited.add(v)
            dfs(v, path, used, visited)
            visited.discard(v)
            path.pop()

    for s in g.entries:
        dfs(s, [], set(), {s})
    all_edges = {e["_i"] for e in g.edges if e["_i"] not in back}
    covered, chosen = set(), []
    happy = [p for p in paths if all(e.get("kind", "main") in ("main", "async") for e in p)]
    if happy:
        best = max(happy, key=len)
        chosen.append(best)
        covered |= {e["_i"] for e in best}
    while covered != all_edges and paths:
        best = max(paths, key=lambda p: (len({e["_i"] for e in p} - covered), -len(p)))
        gain = {e["_i"] for e in best} - covered
        if not gain:
            break
        chosen.append(best)
        covered |= gain
    # transições de retorno (laços): um cenário para cada, do início até a origem do laço
    for bi in sorted(back):
        e = g.edges[bi]
        pre = next((p[:k] for p in paths for k in range(len(p) + 1)
                    if (p[k - 1]["to"] if k else p[0]["from"] if p else None) == e["from"]), None)
        if pre is None:
            continue
        chosen.append(pre + [e])
        covered.add(bi)
    all_edges |= set(back)
    out = []
    for n, p in enumerate(chosen, 1):
        kinds = {e.get("kind", "main") for e in p}
        typ = "failure" if "failure" in kinds else "alt" if "alt" in kinds else "happy"
        first = g.byid[str(p[0]["from"])] if p else g.byid[g.entries[0]]
        last = g.byid[str(p[-1]["to"])] if p else first
        steps = []
        for e in p:
            src, dst = g.byid[str(e["from"])], g.byid[str(e["to"])]
            cond = e.get("condition") or e.get("label") or ""
            steps.append({"from": src.get("label"), "to": dst.get("label"), "action": cond,
                          "kind": e.get("kind", "main"), "edge": e["_i"]})
        out.append({"id": f"CT-{n:02d}", "type": typ, "given": first.get("label"),
                    "steps": steps, "then": last.get("label"),
                    "title": f"{first.get('label')} → {last.get('label')}" +
                             (f" ({next((s['action'] for s in steps if s['kind'] in ('failure', 'alt') and s['action']), '')})"
                              if typ != "happy" else ""),
                    "nodes": [str(p[0]["from"])] + [str(e["to"]) for e in p] if p else [first.get("id")],
                    "edges": [e["_i"] for e in p]})
    for k, x in enumerate(as_list((m.get("qa") or {}).get("extra_scenarios")), len(out) + 1):
        if isinstance(x, str):
            x = {"title": x}
        out.append({"id": f"CT-{k:02d}", "type": "extra", "title": x.get("title", ""), "given": x.get("given", ""),
                    "steps": [{"action": s} for s in as_list(x.get("steps"))], "then": x.get("then", ""),
                    "nodes": [], "edges": []})
    cov = (len(covered) / len(all_edges) * 100) if all_edges else 100.0
    return out, round(cov, 1)


def to_gherkin(m, scs, t):
    lines = [f"# language: {'pt' if t is T['pt-BR'] else 'en'}", f"{t['feature']}: {m['meta']['title']}", ""]
    for s in scs:
        lines.append(f"  {t['scenario']}: {s['id']} {s['title']}")
        if s.get("given"):
            lines.append(f"    {t['given']} {s['given']}")
        acts = [x["action"] or f"{x.get('from', '')} → {x.get('to', '')}" for x in s["steps"]]
        for i, a in enumerate(acts):
            lines.append(f"    {t['whenk'] if i == 0 else t['and']} {a}")
        if s.get("then"):
            lines.append(f"    {t['then']} {s['then']}")
        lines.append("")
    return "\n".join(lines)


def to_csv(scs, t):
    def q(x):
        return '"' + str(x).replace('"', '""') + '"'
    rows = [",".join(map(q, ["ID", t["type"], t["scenario"], t["given"], t["steps"], t["expected"]]))]
    for s in scs:
        acts = " | ".join(x["action"] or f"{x.get('from', '')} → {x.get('to', '')}" for x in s["steps"])
        rows.append(",".join(map(q, [s["id"], s["type"], s["title"], s.get("given", ""), acts, s.get("then", "")])))
    return "\n".join(rows)


def to_md(scs, t):
    rows = [f"| ID | {t['type']} | {t['scenario']} | {t['steps']} | {t['expected']} |", "|---|---|---|---|---|"]
    for s in scs:
        acts = "<br>".join(x["action"] or f"{x.get('from', '')} → {x.get('to', '')}" for x in s["steps"])
        rows.append(f"| {s['id']} | {s['type']} | {s['title']} | {acts} | {s.get('then', '')} |")
    return "\n".join(rows)


# ---------------------------------------------------------------- layout
def layout(g, direction="auto"):
    back = g.back_edges()
    fwd = defaultdict(list)
    indeg = defaultdict(int)
    for e in g.edges:
        if e["_i"] in back:
            continue
        fwd[str(e["from"])].append(str(e["to"]))
        indeg[str(e["to"])] += 1
    layer = {i: 0 for i in g.byid}
    q = deque([i for i in g.byid if indeg[i] == 0])
    deg = dict(indeg)
    while q:
        u = q.popleft()
        for v in fwd[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            deg[v] -= 1
            if deg[v] == 0:
                q.append(v)
    nl = max(layer.values()) + 1 if layer else 1
    layers = [[] for _ in range(nl)]
    for i in g.byid:
        layers[layer[i]].append(i)
    pos = {}
    for L in layers:
        for k, i in enumerate(L):
            pos[i] = k
    preds = defaultdict(list)
    for u, vs in fwd.items():
        for v in vs:
            preds[v].append(u)
    for _ in range(4):
        for L in layers[1:]:
            L.sort(key=lambda i: (sum(pos[p] for p in preds[i]) / len(preds[i]) if preds[i] else pos[i]))
            for k, i in enumerate(L):
                pos[i] = k
        for L in reversed(layers[:-1]):
            L.sort(key=lambda i: (sum(pos[s] for s in fwd[i]) / len(fwd[i]) if fwd[i] else pos[i]))
            for k, i in enumerate(L):
                pos[i] = k
    maxn = max(len(L) for L in layers)
    tb = direction == "TB" or (direction == "auto" and nl > 5)
    xy = {}
    if tb:
        W = PAD * 2 + maxn * NW + (maxn - 1) * TB_GX + 120
        H = PAD * 2 + nl * NH + (nl - 1) * TB_GY
        for li, L in enumerate(layers):
            tot = len(L) * NW + (len(L) - 1) * TB_GX
            x0 = 60 + (W - 120 - tot) / 2
            for k, i in enumerate(L):
                xy[i] = (x0 + k * (NW + TB_GX), PAD + li * (NH + TB_GY))
    else:
        H = PAD * 2 + maxn * NH + (maxn - 1) * GY + 40
        W = PAD * 2 + nl * NW + (nl - 1) * GX
        for li, L in enumerate(layers):
            tot = len(L) * NH + (len(L) - 1) * GY
            y0 = (H - 40 - tot) / 2
            for k, i in enumerate(L):
                xy[i] = (PAD + li * (NW + GX), y0 + k * (NH + GY))
    return xy, W, H, back, tb


# ---------------------------------------------------------------- render
def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def shape(n, x, y):
    t = n.get("type", "step")
    cls = f"n n-{t}"
    w, h = NW, NH
    if t == "decision":
        p = f"{x + w / 2},{y} {x + w},{y + h / 2} {x + w / 2},{y + h} {x},{y + h / 2}"
        s = f'<polygon class="{cls}" points="{p}"/>'
    elif t in ("start", "end"):
        s = f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}"/>'
    elif t == "db":
        s = (f'<path class="{cls}" d="M{x},{y + 10} a{w / 2},10 0 0,1 {w},0 v{h - 20} a{w / 2},10 0 0,1 {-w},0 z"/>'
             f'<path class="n-db-top" d="M{x},{y + 10} a{w / 2},10 0 0,0 {w},0"/>')
    elif t == "queue":
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
             f'<line class="n-sep" x1="{x + w - 14}" y1="{y}" x2="{x + w - 14}" y2="{y + h}"/>'
             f'<line class="n-sep" x1="{x + w - 24}" y1="{y}" x2="{x + w - 24}" y2="{y + h}"/>')
    elif t == "ui":
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
             f'<line class="n-sep" x1="{x}" y1="{y + 12}" x2="{x + w}" y2="{y + 12}"/>')
    elif t == "actor":
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="14"/>'
             f'<circle class="n-icon" cx="{x + 20}" cy="{y + h / 2 - 7}" r="6"/>'
             f'<path class="n-icon" d="M{x + 10},{y + h / 2 + 13} a10,9 0 0,1 20,0"/>')
    else:
        s = f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'
    label, sub = str(n.get("label", n["id"])), str(n.get("sublabel", ""))
    tx = x + w / 2 + (8 if t == "actor" else 0)
    if sub:
        txt = (f'<text class="lbl" x="{tx}" y="{y + h / 2 - 3}">{esc(label)}</text>'
               f'<text class="sub" x="{tx}" y="{y + h / 2 + 14}">{esc(sub)}</text>')
    else:
        txt = f'<text class="lbl" x="{tx}" y="{y + h / 2 + 5}">{esc(label)}</text>'
    return (f'<g class="node" data-id="{esc(n["id"])}" tabindex="0" role="button" '
            f'aria-label="{esc(label)}">{s}{txt}</g>')


def edge_svg(e, xy, back, tb=False):
    a, b = xy[str(e["from"])], xy[str(e["to"])]
    kind = e.get("kind", "main")
    is_back = e["_i"] in back
    if tb:
        if is_back or b[1] <= a[1]:
            left = a[0] < b[0]  # contorna pelo lado da origem para não cruzar o meio
            if left:
                x1, y1 = a[0], a[1] + NH / 2
                x2, y2 = b[0], b[1] + NH / 2
                dx = min(x1, x2) - 50
                d = f"M{x1},{y1} C{dx},{y1} {dx},{y2} {x2 - 2},{y2}"
            else:
                x1, y1 = a[0] + NW, a[1] + NH / 2
                x2, y2 = b[0] + NW, b[1] + NH / 2
                dx = max(x1, x2) + 50
                d = f"M{x1},{y1} C{dx},{y1} {dx},{y2} {x2 + 2},{y2}"
            lx, ly = dx + (8 if left else -8), (y1 + y2) / 2
        else:
            x1, y1 = a[0] + NW / 2, a[1] + NH
            x2, y2 = b[0] + NW / 2, b[1]
            my = (y1 + y2) / 2
            d = f"M{x1},{y1} C{x1},{my} {x2},{my} {x2},{y2 - 2}"
            lx, ly = (x1 + x2) / 2, my
        maxc = 26
    else:
        if is_back or b[0] <= a[0]:
            x1, y1 = a[0] + NW / 2, a[1] + NH
            x2, y2 = b[0] + NW / 2, b[1] + NH
            dy = max(y1, y2) + 46
            d = f"M{x1},{y1} C{x1},{dy} {x2},{dy} {x2},{y2 + 2}"
            lx, ly = (x1 + x2) / 2, dy - 10
        else:
            x1, y1 = a[0] + NW, a[1] + NH / 2
            x2, y2 = b[0], b[1] + NH / 2
            mx = (x1 + x2) / 2
            d = f"M{x1},{y1} C{mx},{y1} {mx},{y2} {x2 - 2},{y2}"
            lx, ly = mx, (y1 + y2) / 2
        maxc = int((GX - 14) / 6.6)
    full = e.get("label") or e.get("condition") or ""
    lt = ""
    if full:
        lab = full if len(full) <= maxc else full[:maxc - 1] + "…"
        wl = 6.6 * len(lab) + 12
        lt = (f'<rect class="elbg" x="{lx - wl / 2}" y="{ly - 10}" width="{wl}" height="18" rx="4"/>'
              f'<text class="elbl" x="{lx}" y="{ly + 3}">{esc(lab)}</text>')
    return (f'<g class="edge e-{kind}" data-i="{e["_i"]}" data-kind="{kind}"><title>{esc(full or kind)}</title>'
            f'<path d="{d}" marker-end="url(#arr-{kind})"/>{lt}</g>')


def table(headers, rows, t):
    if not rows:
        return f'<p class="muted">{esc(t["none"])}</p>'
    h = "".join(f"<th>{esc(x)}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def risk_matrix(risks, t):
    cells = defaultdict(list)
    for k, r in enumerate(risks, 1):
        p, i = LVL.get(str(r.get("probability", "")).lower()), LVL.get(str(r.get("impact", "")).lower())
        if p is not None and i is not None:
            cells[(p, i)].append(f'<span class="rk" title="{esc(r.get("risk"))}">R{k}</span>')
    lv = [t["low"], t["mid"], t["high"]]
    rows = ""
    for p in (2, 1, 0):
        rows += f'<tr><th>{esc(lv[p])}</th>' + "".join(
            f'<td class="h{p + i}">{"".join(cells[(p, i)])}</td>' for i in range(3)) + "</tr>"
    head = "<tr><th></th>" + "".join(f"<th>{esc(x)}</th>" for x in lv) + "</tr>"
    return (f'<table class="matrix"><caption>{esc(t["matrix"])} — {esc(t["prob"])} × {esc(t["imp"])}</caption>'
            f'{head}{rows}</table>')


def happy_story(m, g, scs, t):
    sc = next((s for s in scs if s["type"] == "happy"), None)
    if not sc:
        return ""
    items = [f"<li>{esc(sc['given'])}</li>"]
    for s in sc["steps"]:
        items.append(f"<li>{esc(s['to'])}" + (f' <span class="muted">— {esc(s["action"])}</span>' if s["action"] else "")
                     + "</li>")
    return f'<h3>{esc(t["happy"])}</h3><ol class="story">{"".join(items)}</ol>'


def exec_md(m, t):
    b = m.get("business") or {}
    out = [f"# {m['meta']['title']}", ""]
    if m["meta"].get("status"):
        out.append(f"**{t['status']}:** {m['meta']['status']}  ")
    if b.get("summary"):
        out += ["", b["summary"], ""]
    for key, lab in (("impact", "impact"), ("open_questions", "questions")):
        if as_list(b.get(key)):
            out += [f"## {t[lab]}"] + [f"- {x}" for x in b[key]] + [""]
    if as_list(b.get("decisions")):
        out += [f"## {t['decisions']}"] + [f"- {d.get('decision')} — {d.get('owner', '')} {d.get('due', '')} "
                                           f"({d.get('status', '')})" for d in b["decisions"] if isinstance(d, dict)] + [""]
    if as_list(b.get("risks")):
        out += [f"## {t['risks']}"] + [f"- {r.get('risk')} ({t['prob']}: {r.get('probability')}, {t['imp']}: "
                                       f"{r.get('impact')}) — {r.get('mitigation', '')}" for r in b["risks"]
                                       if isinstance(r, dict)] + [""]
    if as_list(b.get("metrics")):
        out += [f"## {t['metrics']}"] + [f"- {x.get('name')}: {t['target']} {x.get('target', '')}"
                                         for x in b["metrics"] if isinstance(x, dict)]
    return "\n".join(out)


def render(m, diags, view="all"):
    meta = m.get("meta") or {}
    lang = "en" if str(meta.get("lang", "pt-BR")).lower().startswith("en") else "pt-BR"
    t = T[lang]
    g = Graph(m)
    xy, W, H, back, tb = layout(g, str(meta.get("direction", "auto")).upper() if meta.get("direction") else "auto")
    scs, cov = scenarios(m, g)
    b = m.get("business") or {}
    tech = m.get("tech") or {}
    qa = m.get("qa") or {}

    defs = "".join(f'<marker id="arr-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                   f'orient="auto-start-reverse"><path class="m-{k}" d="M0,0 L10,5 L0,10 z"/></marker>'
                   for k in EDGE_KINDS)
    edges = "".join(edge_svg(e, xy, back, tb) for e in g.edges)
    nodes = "".join(shape(n, *xy[str(n["id"])]) for n in g.byid.values())
    svg = (f'<svg id="dia" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
           f'role="img" aria-label="{esc(meta.get("title"))}"><defs>{defs}</defs>'
           f'<g id="edges">{edges}</g><g id="nodes">{nodes}</g></svg>')

    # business
    risks = [r for r in as_list(b.get("risks")) if isinstance(r, dict)]
    biz = [f'<div class="card lead"><h2>{esc(t["summary"])}</h2><p>{esc(b.get("summary", t["none"]))}</p></div>']
    if b.get("problem"):
        biz.append(f'<div class="card"><h3>{esc(t["problem"])}</h3><p>{esc(b["problem"])}</p></div>')
    grid = []
    if as_list(b.get("impact")):
        grid.append(f'<div class="card"><h3>{esc(t["impact"])}</h3><ul>' +
                    "".join(f"<li>{esc(x)}</li>" for x in b["impact"]) + "</ul></div>")
    if as_list(b.get("open_questions")):
        grid.append(f'<div class="card"><h3>{esc(t["questions"])}</h3><ul>' +
                    "".join(f"<li>{esc(x)}</li>" for x in b["open_questions"]) + "</ul></div>")
    if grid:
        biz.append(f'<div class="grid2">{"".join(grid)}</div>')
    biz.append(f'<div class="card"><h3>{esc(t["decisions"])}</h3>' + table(
        [t["decision"], t["owner"], t["due"], t["status"]],
        [[esc(d.get("decision")), esc(d.get("owner")), esc(d.get("due")), f'<span class="pill">{esc(d.get("status", t["open"]))}</span>']
         for d in as_list(b.get("decisions")) if isinstance(d, dict)], t) + "</div>")
    if risks:
        biz.append(f'<div class="card"><h3>{esc(t["risks"])}</h3><div class="riskwrap">{risk_matrix(risks, t)}' + table(
            ["#", t["risk"], t["prob"], t["imp"], t["mitig"], t["owner"]],
            [[f"R{k}", esc(r.get("risk")), esc(r.get("probability")), esc(r.get("impact")), esc(r.get("mitigation")),
              esc(r.get("owner"))] for k, r in enumerate(risks, 1)], t) + "</div></div>")
    if as_list(b.get("metrics")):
        biz.append(f'<div class="card"><h3>{esc(t["metrics"])}</h3>' + table(
            [t["metric"], t["current"], t["target"]],
            [[esc(x.get("name")), esc(x.get("current", "—")), f'<strong>{esc(x.get("target"))}</strong>']
             for x in b["metrics"] if isinstance(x, dict)], t) + "</div>")
    if as_list(b.get("timeline")):
        biz.append(f'<div class="card"><h3>{esc(t["timeline"])}</h3><ol class="tl">' + "".join(
            f'<li class="st-{esc(str(x.get("status", "")).lower())}"><strong>{esc(x.get("phase"))}</strong>'
            f'<span>{esc(x.get("when"))}</span><em>{esc(x.get("status", ""))}</em></li>'
            for x in b["timeline"] if isinstance(x, dict)) + "</ol></div>")
    if as_list(b.get("costs")):
        biz.append(f'<div class="card"><h3>{esc(t["costs"])}</h3>' + table(
            [t["item"], t["value"]], [[esc(x.get("item")), esc(x.get("value"))] for x in b["costs"] if isinstance(x, dict)],
            t) + "</div>")
    biz.append(f'<div class="card">{happy_story(m, g, scs, t)}</div>')
    biz.append(f'<button class="btn" data-copy="exec">{esc(t["copy_exec"])}</button>')

    # flow
    legend = "".join(f'<label><input type="checkbox" checked data-kind="{k}"> <i class="lg lg-{k}"></i>{esc(t["l_" + ("fail" if k == "failure" else k)])}</label>'
                     for k in ("main", "alt", "failure", "async"))
    flow = (f'<div class="toolbar"><span class="muted">{esc(t["show"])}:</span>{legend}'
            f'<span class="sp"></span><button class="btn" id="zoom" data-fit="1">{esc(t["zoom100"])}</button><button class="btn" id="svgdl">{esc(t["export_svg"])}</button>'
            f'<button class="btn" id="pngdl">{esc(t["export_png"])}</button></div>'
            f'<div class="flowwrap"><div class="canvas fit">{svg}</div><aside id="panel" aria-live="polite">'
            f'<p class="muted">{esc(t["click_node"])}</p></aside></div>')

    # qa
    tl = {"happy": t["happy_t"], "alt": t["alt_t"], "failure": t["fail_t"], "extra": t["extra_t"]}
    qrows = []
    for s in scs:
        acts = "".join(f"<li>{esc(x['action'] or (str(x.get('from', '')) + ' → ' + str(x.get('to', ''))))}</li>" for x in s["steps"])
        hl = (f'<button class="lnk" data-hl="{esc(json.dumps({"n": s["nodes"], "e": s["edges"]}))}">{esc(t["highlight"])}</button>'
              if s["nodes"] else "")
        qrows.append([f"<strong>{esc(s['id'])}</strong>", f'<span class="pill p-{s["type"]}">{esc(tl[s["type"]])}</span>',
                      esc(s["title"]), f"<strong>{esc(t['given'])}</strong> {esc(s.get('given'))}<ol>{acts}</ol>",
                      esc(s.get("then")), hl])
    qa_html = (f'<div class="card"><h2>{esc(t["scenarios"])}</h2><p>{esc(t["coverage"])}: <strong>{cov}%</strong> · '
               f'{len(scs)} {esc(t["scenarios"]).lower()}</p>'
               f'<div class="row"><button class="btn" data-copy="gherkin">{esc(t["copy_g"])}</button>'
               f'<button class="btn" data-copy="csv">{esc(t["copy_csv"])}</button></div>' +
               table(["ID", t["type"], t["scenario"], t["steps"], t["expected"], ""], qrows, t) + "</div>")
    for key, lab in (("test_data", "test_data"), ("out_of_scope", "oos")):
        if as_list(qa.get(key)):
            qa_html += f'<div class="card"><h3>{esc(t[lab])}</h3><ul>' + "".join(f"<li>{esc(x)}</li>" for x in qa[key]) + "</ul></div>"

    # tech
    def ev(x):
        refs = [x] if isinstance(x, str) else as_list(x)
        return "<br>".join(f"<code>{esc(r)}</code>" for r in refs)
    comp = [[f"<code>{esc(n['id'])}</code>", esc(n.get("label")), esc(n.get("type", "step")), esc(n.get("owner")),
             esc(n.get("detail")), ev(n.get("evidence"))] for n in g.byid.values()]
    trans = [[f"{esc(g.byid[str(e['from'])].get('label'))} → {esc(g.byid[str(e['to'])].get('label'))}",
              f'<span class="pill p-{esc(e.get("kind"))}">{esc(e.get("kind"))}</span>',
              esc(e.get("condition") or e.get("label")), ev(e.get("evidence"))] for e in g.edges]
    fails = [e for e in g.edges if e.get("kind") == "failure"]
    tech_html = (f'<div class="card"><h2>{esc(t["components"])}</h2>' +
                 table(["id", "label", t["type"], t["owner"], t["detail"], t["evidence"]], comp, t) + "</div>" +
                 f'<div class="card"><h3>{esc(t["transitions"])}</h3>' +
                 table([t["transitions"], t["kind"], t["condition"], t["evidence"]], trans, t) + "</div>" +
                 f'<div class="card"><h3>{esc(t["failures"])}</h3><ul>' +
                 ("".join(f"<li>{esc(g.byid[str(e['from'])].get('label'))} → {esc(g.byid[str(e['to'])].get('label'))}: "
                          f"{esc(e.get('condition') or e.get('label'))}</li>" for e in fails) or f"<li>{esc(t['none'])}</li>") +
                 "</ul></div>")
    if as_list(tech.get("nfr")):
        tech_html += f'<div class="card"><h3>{esc(t["nfr"])}</h3>' + table(
            [t["item"], t["target"]], [[esc(x.get("name")), esc(x.get("target"))] for x in tech["nfr"] if isinstance(x, dict)], t) + "</div>"
    if as_list(tech.get("notes")):
        tech_html += f'<div class="card"><h3>{esc(t["notes"])}</h3><ul>' + "".join(f"<li>{esc(x)}</li>" for x in tech["notes"]) + "</ul></div>"
    sev = {"error": "ERR", "warning": "AVISO" if lang == "pt-BR" else "WARN", "info": "INFO"}
    tech_html += (f'<div class="card"><h3>{esc(t["diagnostics"])}</h3>' + table(
        ["code", "", "subject", "message"],
        [[f"<code>{esc(d['code'])}</code>", esc(sev[d["severity"]]), esc(d["subject"]), esc(d["message"])] for d in diags],
        t) + "</div>")

    tabs = [("business", biz_html := "".join(biz)), ("flow", flow), ("qa", qa_html), ("tech", tech_html)]
    if view == "business":
        tabs = [tabs[0], tabs[1]]
    elif view == "tech":
        tabs = tabs[1:]
    first = tabs[0][0]
    nav = "".join(f'<button role="tab" id="t-{k}" aria-controls="p-{k}" aria-selected="{"true" if k == first else "false"}">'
                  f'{esc(t[k])}</button>' for k, _ in tabs)
    panels = "".join(f'<section role="tabpanel" id="p-{k}" aria-labelledby="t-{k}" {"" if k == first else "hidden"}>'
                     f'<h2 class="ponly">{esc(t[k])}</h2>{v}</section>' for k, v in tabs)
    data = {"nodes": {k: {kk: vv for kk, vv in n.items() if not kk.startswith("_")} for k, n in g.byid.items()},
            "edges": [{kk: vv for kk, vv in e.items()} for e in g.edges],
            "exec": exec_md(m, t), "gherkin": to_gherkin(m, scs, t), "csv": to_csv(scs, t), "t": t,
            "title": meta.get("title", "flowbrief")}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    status = f'<span class="pill">{esc(meta.get("status"))}</span>' if meta.get("status") else ""
    sub = " · ".join(esc(x) for x in (meta.get("subtitle"), meta.get("owner"), meta.get("date")) if x)
    srcs = ", ".join(esc(s) for s in as_list(meta.get("sources")))
    return PAGE.format(lang=lang, title=esc(meta.get("title")), sub=sub, status=status, nav=nav, panels=panels,
                       data=blob, css=CSS, js=JS, gen=esc(t["generated"]) + f" {VERSION}",
                       srcs=(f' · {esc(t["sources"])}: {srcs}' if srcs else ""), theme=esc(t["theme"]),
                       printl=esc(t["print"]))


PAGE = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="generator" content="FlowBrief"><title>{title}</title><style>{css}</style></head>
<body><header><div><h1>{title} {status}</h1><p class="muted">{sub}</p></div>
<div class="hbtn"><button class="btn" id="theme">{theme}</button><button class="btn" onclick="window.print()">{printl}</button></div></header>
<nav role="tablist">{nav}</nav><main>{panels}</main>
<footer class="muted">{gen}{srcs}</footer>
<script type="application/json" id="fb-data">{data}</script><script>{js}</script></body></html>"""

CSS = """
:root{--bg:#f7f7f5;--fg:#1d1f21;--mut:#6b7075;--card:#fff;--bd:#e3e3df;--acc:#1f6feb;--main:#1f6feb;--alt:#c98a00;--fail:#d1242f;--async:#7a7f85;
--node:#fff;--nodebd:#9aa0a6;--dec:#fff6d6;--db:#eaf3ff;--ext:#f3f3f3;--act:#eefbf1;--hl:#ffd33d}
[data-theme=dark]{--bg:#0f1115;--fg:#e6e6e6;--mut:#9aa0a6;--card:#171a20;--bd:#2a2f37;--acc:#58a6ff;--main:#58a6ff;--alt:#e3b341;--fail:#ff6b6b;--async:#8b949e;
--node:#1d2129;--nodebd:#4b525c;--dec:#2d2814;--db:#132238;--ext:#22262d;--act:#13261a;--hl:#e3b341}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;padding:20px 28px 8px}
h1{font-size:22px;margin:0}h2{font-size:18px;margin:0 0 8px}h3{font-size:15px;margin:0 0 8px}
.muted{color:var(--mut)}nav{display:flex;gap:4px;padding:0 28px;border-bottom:1px solid var(--bd)}
nav button{background:none;border:0;border-bottom:3px solid transparent;padding:10px 14px;font:inherit;color:var(--mut);cursor:pointer}
nav button[aria-selected=true]{color:var(--fg);border-color:var(--acc);font-weight:600}
main{padding:20px 28px}section{max-width:1200px}.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px 18px;margin:0 0 14px}
.lead p{font-size:17px;margin:0}.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--bd);vertical-align:top}
th{font-size:13px;color:var(--mut);font-weight:600}td ol{margin:4px 0 0 18px;padding:0}
.pill{display:inline-block;font-size:12px;padding:1px 8px;border-radius:99px;border:1px solid var(--bd);background:var(--bg)}
.p-failure,.p-fail{color:var(--fail);border-color:var(--fail)}.p-alt{color:var(--alt);border-color:var(--alt)}.p-happy,.p-main{color:var(--main);border-color:var(--main)}
.btn{font:inherit;font-size:13px;padding:6px 12px;border:1px solid var(--bd);background:var(--card);color:var(--fg);border-radius:7px;cursor:pointer}
.btn:hover{border-color:var(--acc)}.lnk{background:none;border:0;color:var(--acc);cursor:pointer;font:inherit;font-size:13px}
.row{display:flex;gap:8px;margin:8px 0}.hbtn{display:flex;gap:8px}
.riskwrap{display:grid;grid-template-columns:minmax(220px,300px) 1fr;gap:16px}@media(max-width:760px){.riskwrap{grid-template-columns:1fr}}
.matrix td{width:30%;height:44px;text-align:center;border:1px solid var(--bd)}.matrix caption{font-size:13px;color:var(--mut);text-align:left;margin-bottom:6px}
.h0{background:rgba(46,160,67,.12)}.h1{background:rgba(46,160,67,.08)}.h2{background:rgba(227,179,65,.18)}.h3{background:rgba(255,107,107,.18)}.h4{background:rgba(209,36,47,.28)}
.rk{display:inline-block;font-size:12px;font-weight:700;margin:2px;padding:1px 5px;border-radius:4px;background:var(--card);border:1px solid var(--bd)}
.tl{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:10px}.tl li{flex:1 1 160px;border-left:3px solid var(--acc);padding:4px 10px;display:flex;flex-direction:column}
.tl em{font-size:12px;color:var(--mut)}.story li{margin:3px 0}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-bottom:10px;font-size:13px}.sp{flex:1}
.lg{display:inline-block;width:22px;height:0;border-top:2px solid;vertical-align:middle;margin-right:4px}
.lg-main{border-color:var(--main)}.lg-alt{border-color:var(--alt)}.lg-failure{border-color:var(--fail);border-top-style:dashed}.lg-async{border-color:var(--async);border-top-style:dotted}
.flowwrap{display:grid;grid-template-columns:1fr 300px;gap:14px}@media(max-width:900px){.flowwrap{grid-template-columns:1fr}}
.canvas{overflow:auto;background:var(--card);border:1px solid var(--bd);border-radius:10px;max-height:78vh}
#panel{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px;font-size:14px;align-self:start}
#panel code{font-size:12px}.canvas.fit svg{max-width:100%;height:auto}td:first-child{white-space:nowrap}svg text{font-family:system-ui,sans-serif}
.n{fill:var(--node);stroke:var(--nodebd);stroke-width:1.5}.n-decision{fill:var(--dec)}.n-db{fill:var(--db)}.n-external{fill:var(--ext);stroke-dasharray:5 4}
.n-actor{fill:var(--act)}.n-start,.n-end{fill:var(--card);stroke:var(--fg);stroke-width:2}.n-db-top,.n-sep{fill:none;stroke:var(--nodebd);stroke-width:1.5}
.n-icon{fill:none;stroke:var(--fg);stroke-width:1.6}.lbl{font-size:13px;font-weight:600;text-anchor:middle;fill:var(--fg)}
.sub{font-size:11px;text-anchor:middle;fill:var(--mut)}.node{cursor:pointer;outline:none}.node:focus .n,.node:hover .n{stroke:var(--acc);stroke-width:2.5}
.edge path{fill:none;stroke-width:2}.e-main path{stroke:var(--main)}.e-alt path{stroke:var(--alt)}.e-failure path{stroke:var(--fail);stroke-dasharray:7 5}
.e-async path{stroke:var(--async);stroke-dasharray:2 4}.m-main{fill:var(--main)}.m-alt{fill:var(--alt)}.m-failure{fill:var(--fail)}.m-async{fill:var(--async)}
.elbg{fill:var(--card);stroke:var(--bd)}.elbl{font-size:11px;text-anchor:middle;fill:var(--fg)}
.dim .node,.dim .edge{opacity:.18}.dim .on{opacity:1}.on .n{stroke:var(--hl);stroke-width:3}.on.edge path{stroke-width:3.5}
.sel .n{stroke:var(--acc);stroke-width:3}.ponly{display:none}footer{padding:10px 28px 30px;font-size:12px}
@media print{nav,.btn,.lnk,.toolbar,.hbtn,#panel{display:none!important}section[hidden]{display:block!important}.ponly{display:block;margin-top:18px}
.flowwrap{display:block}.canvas{max-height:none;overflow:visible;border:0}body{background:#fff}.card{break-inside:avoid}svg{max-width:100%;height:auto}}
"""

JS = r"""
(function(){
const D=JSON.parse(document.getElementById('fb-data').textContent),t=D.t;
const root=document.documentElement;const K={main:t.l_main,alt:t.l_alt,failure:t.l_fail,async:t.l_async};
try{const s=localStorage.getItem('fb-theme');if(s)root.dataset.theme=s;else if(matchMedia('(prefers-color-scheme: dark)').matches)root.dataset.theme='dark'}catch(e){}
document.getElementById('theme').onclick=()=>{root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('fb-theme',root.dataset.theme)}catch(e){}};
const tabs=[...document.querySelectorAll('[role=tab]')];
function sel(b){tabs.forEach(x=>{const on=x===b;x.setAttribute('aria-selected',on);document.getElementById(x.getAttribute('aria-controls')).hidden=!on});b.focus();try{history.replaceState(null,'','#'+b.id.slice(2))}catch(e){}}
tabs.forEach((b,i)=>{b.onclick=()=>sel(b);b.onkeydown=e=>{if(e.key==='ArrowRight')sel(tabs[(i+1)%tabs.length]);if(e.key==='ArrowLeft')sel(tabs[(i-1+tabs.length)%tabs.length])}});
const h=location.hash.slice(1),ht=document.getElementById('t-'+h);if(ht)sel(ht);
const svg=document.getElementById('dia');
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function clear(){svg&&svg.classList.remove('dim');document.querySelectorAll('.on,.sel').forEach(x=>x.classList.remove('on','sel'))}
function show(id){const n=D.nodes[id];if(!n)return;clear();svg.querySelector(`.node[data-id="${CSS.escape(id)}"]`).classList.add('sel');
 const ins=D.edges.filter(e=>String(e.to)===id),outs=D.edges.filter(e=>String(e.from)===id);
 const ev=[].concat(n.evidence||[]).map(x=>`<code>${esc(x)}</code>`).join('<br>');
 const li=(arr,k)=>arr.map(e=>`<li>${esc(D.nodes[e[k]].label)} <span class="pill p-${esc(e.kind)}">${esc(K[e.kind]||e.kind)}</span> ${esc(e.condition||e.label||'')}</li>`).join('');
 document.getElementById('panel').innerHTML=`<h3>${esc(n.label)}</h3><p class="muted">${esc(n.type||'step')}${n.owner?' · '+esc(n.owner):''}</p>${n.sublabel?`<p>${esc(n.sublabel)}</p>`:''}${n.detail?`<p>${esc(n.detail)}</p>`:''}${ev?`<p><strong>${t.evidence}</strong><br>${ev}</p>`:''}${ins.length?`<p><strong>${t.in}</strong></p><ul>${li(ins,'from')}</ul>`:''}${outs.length?`<p><strong>${t.out}</strong></p><ul>${li(outs,'to')}</ul>`:''}`}
if(svg){svg.querySelectorAll('.node').forEach(g=>{g.onclick=()=>show(g.dataset.id);g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show(g.dataset.id)}}});
 svg.addEventListener('click',e=>{if(e.target===svg)clear()});
 document.querySelectorAll('[data-kind]').forEach(c=>{if(c.tagName==='INPUT')c.onchange=()=>svg.querySelectorAll('.e-'+c.dataset.kind).forEach(x=>x.style.display=c.checked?'':'none')})}
document.querySelectorAll('[data-hl]').forEach(b=>b.onclick=()=>{const p=JSON.parse(b.dataset.hl);sel(document.getElementById('t-flow'));clear();svg.classList.add('dim');
 p.n.forEach(id=>{const g=svg.querySelector(`.node[data-id="${CSS.escape(String(id))}"]`);g&&g.classList.add('on')});
 p.e.forEach(i=>{const g=svg.querySelector(`.edge[data-i="${i}"]`);g&&g.classList.add('on')})});
document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=async()=>{const txt=D[b.dataset.copy];const old=b.textContent;
 try{await navigator.clipboard.writeText(txt)}catch(e){const a=document.createElement('textarea');a.value=txt;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove()}
 b.textContent=t.copied;setTimeout(()=>b.textContent=old,1400)});
function svgText(){const c=svg.cloneNode(true);const cs=getComputedStyle(root);let css='';for(const s of document.styleSheets){try{for(const r of s.cssRules)if(/\.(n|e-|m-|lbl|sub|elb|edge|node)/.test(r.selectorText||''))css+=r.cssText}catch(e){}}
 const vars=['--node','--nodebd','--dec','--db','--ext','--act','--main','--alt','--fail','--async','--fg','--mut','--card','--bd','--acc','--hl'].map(v=>v+':'+cs.getPropertyValue(v)).join(';');
 const st=document.createElementNS('http://www.w3.org/2000/svg','style');st.textContent=`svg{${vars};background:${cs.getPropertyValue('--card')}}`+css;c.insertBefore(st,c.firstChild);return new XMLSerializer().serializeToString(c)}
function dl(name,url){const a=document.createElement('a');a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove()}
const slug=(D.title||'flowbrief').toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
const z=document.getElementById('zoom');if(z)z.onclick=()=>{const c=document.querySelector('.canvas');const f=c.classList.toggle('fit');z.textContent=f?t.zoom100:t.zoomfit};
const sd=document.getElementById('svgdl');if(sd)sd.onclick=()=>dl(slug+'.svg',URL.createObjectURL(new Blob([svgText()],{type:'image/svg+xml'})));
const pd=document.getElementById('pngdl');if(pd)pd.onclick=()=>{const img=new Image();img.onload=()=>{const k=2,c=document.createElement('canvas');c.width=svg.width.baseVal.value*k;c.height=svg.height.baseVal.value*k;const x=c.getContext('2d');x.scale(k,k);x.drawImage(img,0,0);dl(slug+'.png',c.toDataURL('image/png'))};img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svgText())};
})();
"""


# ---------------------------------------------------------------- mermaid import
MM_NODE = re.compile(r"([A-Za-z_][\w-]*)\s*(\(\[.*?\]\)|\[\(.*?\)\]|\(\(.*?\)\)|\{.*?\}|\[\[.*?\]\]|\[.*?\]|\(.*?\))?")
MM_EDGE = re.compile(r"\s*(-\.->|==>|-->|---|-\.-|--x|--o)\s*(?:\|([^|]*)\|)?\s*")


def import_mermaid(text, title):
    nodes, edges = {}, []

    def node(tok):
        m = MM_NODE.match(tok.strip())
        if not m:
            return None
        nid, sh = m.group(1), m.group(2) or ""
        typ, lab = "step", nid
        if sh:
            if sh.startswith("(["):
                typ, lab = "start", sh[2:-2]
            elif sh.startswith("[("):
                typ, lab = "db", sh[2:-2]
            elif sh.startswith("(("):
                typ, lab = "start", sh[2:-2]
            elif sh.startswith("{"):
                typ, lab = "decision", sh[1:-1]
            elif sh.startswith("[["):
                typ, lab = "service", sh[2:-2]
            else:
                lab = sh[1:-1]
        lab = lab.strip().strip('"')
        if nid not in nodes:
            nodes[nid] = {"id": nid, "label": lab or nid, "type": typ}
        elif sh:
            nodes[nid].update({"label": lab, "type": typ})
        return nid

    for raw in text.splitlines():
        line = raw.split("%%")[0].strip().rstrip(";")
        if not line or re.match(r"^(flowchart|graph|subgraph|end|classDef|class|style|click|linkStyle|direction)\b", line):
            continue
        line = re.sub(r"--\s+([^-|>]+?)\s+-->", r"-->|\1|", line)
        parts = MM_EDGE.split(line)
        if len(parts) == 1:
            node(parts[0])
            continue
        prev = node(parts[0])
        for i in range(1, len(parts) - 1, 3):
            op, lab, nxt = parts[i], parts[i + 1], node(parts[i + 2])
            if prev and nxt:
                kind = "async" if op in ("-.->", "-.-") else "failure" if op == "--x" else "main"
                e = {"from": prev, "to": nxt, "kind": kind}
                if lab:
                    e["label"] = lab.strip()
                edges.append(e)
            prev = nxt
    outs = {e["from"] for e in edges}
    for n in nodes.values():
        if n["type"] == "step" and n["id"] not in outs and any(e["to"] == n["id"] for e in edges):
            n["type"] = "end"
    return {"schemaVersion": 1, "meta": {"title": title, "lang": "pt-BR", "status": "rascunho",
                                         "sources": ["importado de Mermaid"]},
            "business": {"summary": ""}, "nodes": list(nodes.values()), "edges": edges, "qa": {}, "tech": {}}


TEMPLATE = {
    "schemaVersion": 1,
    "meta": {"title": "Título do fluxo", "subtitle": "Contexto em uma linha", "lang": "pt-BR",
             "status": "rascunho", "owner": "Time / pessoa", "date": "AAAA-MM-DD", "sources": ["docs/spec.md"]},
    "business": {"summary": "O que é, por que importa e qual decisão se espera.", "problem": "",
                 "impact": [], "decisions": [{"decision": "", "owner": "", "due": "", "status": "aberta"}],
                 "risks": [{"risk": "", "probability": "média", "impact": "alto", "mitigation": "", "owner": ""}],
                 "metrics": [{"name": "", "current": "", "target": ""}], "timeline": [], "costs": [],
                 "open_questions": []},
    "nodes": [{"id": "inicio", "label": "Usuário inicia", "type": "start"},
              {"id": "valida", "label": "Dados válidos?", "type": "decision"},
              {"id": "salva", "label": "API grava pedido", "type": "service", "evidence": ["src/api/pedido.ts:42"]},
              {"id": "erro", "label": "Mostra erro", "type": "end"},
              {"id": "fim", "label": "Pedido criado", "type": "end"}],
    "edges": [{"from": "inicio", "to": "valida"},
              {"from": "valida", "to": "salva", "label": "sim"},
              {"from": "valida", "to": "erro", "label": "não", "kind": "failure", "condition": "CPF inválido"},
              {"from": "salva", "to": "fim"}],
    "qa": {"extra_scenarios": [], "test_data": [], "out_of_scope": []},
    "tech": {"notes": [], "nfr": [{"name": "Latência p95", "target": "< 300 ms"}]},
}


def write_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".flowbrief-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def main(argv):
    ap = argparse.ArgumentParser(prog="flowbrief", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("template")
    p.add_argument("--lang", default="pt-BR")
    for name in ("validate", "render", "scenarios"):
        p = sp.add_parser(name)
        p.add_argument("model")
        p.add_argument("--json", action="store_true")
        p.add_argument("--repo-root")
        if name == "render":
            p.add_argument("-o", "--out", required=True)
            p.add_argument("--view", choices=["all", "business", "tech"], default="all")
        if name == "scenarios":
            p.add_argument("--format", choices=["md", "gherkin", "csv"], default="md")
    p = sp.add_parser("import-mermaid")
    p.add_argument("file")
    p.add_argument("--title", default="Fluxo importado")
    p.add_argument("--json", action="store_true", help="(saída já é JSON)")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0

    if a.cmd == "template":
        m = json.loads(json.dumps(TEMPLATE))
        if a.lang.lower().startswith("en"):
            m["meta"]["lang"] = "en"
        print(json.dumps(m, ensure_ascii=False, indent=2))
        return 0
    if a.cmd == "import-mermaid":
        try:
            text = Path(a.file).read_text(encoding="utf-8")
        except OSError as ex:
            print(json.dumps(envelope("flowbrief", [diag("FL000", "error", a.file, "Arquivo ilegível", str(ex))]),
                             ensure_ascii=False))
            return 2
        print(json.dumps(import_mermaid(text, a.title), ensure_ascii=False, indent=2))
        return 0
    try:
        m = load(a.model)
    except SystemExit as ex:
        print(ex.code)
        return 2
    ds = validate(m, a.repo_root)
    errs = [d for d in ds if d["severity"] == "error"]
    if a.cmd == "validate":
        if a.json:
            print(json.dumps(envelope("flowbrief", ds, {"nodes": len(as_list(m.get("nodes"))),
                                                       "edges": len(as_list(m.get("edges")))}), ensure_ascii=False, indent=2))
        else:
            for d in ds:
                print(f"[{d['severity'][:4].upper()}] {d['code']} {d['subject']}: {d['message']}"
                      + (f" ({d['evidence']})" if d.get("evidence") else "") + (f"\n        → {d['fix']}" if d.get("fix") else ""))
            print(("OK" if not errs else "FALHOU") + f" — {len(errs)} erro(s), {len(ds) - len(errs)} aviso(s)")
        return 1 if errs else 0
    if errs:
        out = envelope("flowbrief", ds, {"written": False})
        print(json.dumps(out, ensure_ascii=False, indent=2) if a.json else
              "Modelo com erros; nada foi gerado. Rode 'validate' para os detalhes.\n" +
              "\n".join(f"  {d['code']} {d['subject']}: {d['message']}" for d in errs))
        return 1
    if a.cmd == "scenarios":
        lang = "en" if str((m.get("meta") or {}).get("lang", "")).lower().startswith("en") else "pt-BR"
        scs, cov = scenarios(m)
        if a.json:
            print(json.dumps(envelope("flowbrief", ds, {"coverage": cov, "scenarios": scs}), ensure_ascii=False, indent=2))
        else:
            t = T[lang]
            print({"md": to_md, "gherkin": lambda s, tt: to_gherkin(m, s, tt), "csv": to_csv}[a.format](scs, t))
        return 0
    page = render(m, ds, a.view)
    write_atomic(a.out, page)
    scs, cov = scenarios(m)
    res = {"written": True, "out": str(a.out), "bytes": len(page.encode()), "scenarios": len(scs), "coverage": cov}
    if a.json:
        print(json.dumps(envelope("flowbrief", ds, res), ensure_ascii=False, indent=2))
    else:
        print(f"Gerado {a.out} ({res['bytes']} bytes) — {len(scs)} cenários, cobertura {cov}%, "
              f"{len(ds)} aviso(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
