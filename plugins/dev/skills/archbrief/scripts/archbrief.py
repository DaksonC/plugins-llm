#!/usr/bin/env python3
"""ArchBrief — mapa de arquitetura navegável em que cada componente mostra a decisão que o justifica.

Comandos:
  archbrief.py template [--lang pt-BR|en]                      modelo inicial (JSON)
  archbrief.py validate MODEL.json [--repo-root DIR] [--json]
  archbrief.py render   MODEL.json -o SAIDA.html [--repo-root DIR] [--json]
  archbrief.py export-adr MODEL.json --out docs/adr [--force] [--json]

Só biblioteca padrão. Exit: 0 ok, 1 erros no modelo, 2 uso incorreto/arquivo ilegível.
render e export-adr são fail-closed: com erro de validação nada é escrito.
"""
import argparse
import html
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import defaultdict, deque
from pathlib import Path

VERSION = "1.0.0"
NODE_TYPES = {"person", "system", "external", "container", "service", "web", "mobile", "gateway", "db", "queue",
              "cache", "storage", "function", "component"}
EDGE_KINDS = {"sync", "async", "data"}
STATUSES = {"proposed", "accepted", "superseded", "deprecated", "rejected", "hypothesis"}
SOURCES = {"documented", "inferred", "proposed"}
IMPACT = {"++": 2, "+": 1, "0": 0, "-": -1, "--": -2}
PRIO = {"alta": 2, "high": 2, "média": 1, "media": 1, "medium": 1, "baixa": 0, "low": 0}
LVL = {"baixa": 0, "baixo": 0, "low": 0, "média": 1, "media": 1, "médio": 1, "medio": 1, "medium": 1,
       "alta": 2, "alto": 2, "high": 2}
EVID = re.compile(r"^(?P<path>[^:\s]+):(?P<a>\d+)(?:-(?P<b>\d+))?$")
NW, NH, GX, GY, PAD = 196, 70, 150, 44, 40
TB_GX, TB_GY = 48, 84

T = {
    "pt-BR": {
        "overview": "Visão geral", "map": "Mapa", "decisions": "Decisões", "quality": "Qualidade",
        "summary": "Resumo", "goals": "Objetivos", "non_goals": "Fora do escopo", "constraints": "Restrições",
        "assumptions": "Premissas", "scale": "Escala esperada", "risks": "Riscos", "risk": "Risco",
        "prob": "Probabilidade", "imp": "Impacto", "mitig": "Mitigação", "related": "Decisões relacionadas",
        "to_confirm": "Hipóteses a confirmar", "to_confirm_help": "Decisões deduzidas do código, sem registro de por que foram tomadas. Confirme com quem decidiu antes de tratá-las como fato.",
        "reviews": "Gatilhos de revisão", "stats": "Decisões por status", "level": "Nível", "open_level": "Abrir nível",
        "click": "Clique em um elemento para ver o que é e por que é assim.", "why": "Por que é assim",
        "no_dec": "Nenhuma decisão registrada para este elemento.", "see_dec": "Ver decisão", "show_map": "Mostrar no mapa",
        "context": "Contexto", "options": "Opções consideradas", "option": "Opção", "pros": "Prós", "cons": "Contras",
        "chosen": "Escolhida", "decision": "Decisão", "rationale": "Justificativa", "consequences": "Consequências",
        "positive": "Positivas", "negative": "Negativas", "review": "Revisar quando", "supersedes": "Substitui",
        "superseded_by": "Substituída por", "evidence": "Evidência", "refs": "Referências", "copy_md": "Copiar ADR (Markdown)",
        "copied": "Copiado!", "all": "Todas", "search": "Buscar decisão…", "attr": "Atributo", "target": "Meta",
        "priority": "Prioridade", "conflicts": "Trade-offs a explicar", "conflicts_help": "Decisões aceitas que prejudicam um atributo de prioridade alta sem consequência negativa registrada.",
        "matrix": "Impacto das decisões nos atributos de qualidade", "net": "Saldo", "none": "Nada registrado.",
        "tech": "Tecnologia", "owner": "Responsável", "detail": "Detalhe", "in": "Entradas", "out": "Saídas",
        "theme": "Tema", "print": "Imprimir", "export_svg": "Baixar SVG", "generated": "Gerado por ArchBrief",
        "sources": "Fontes", "mode_design": "Projeto novo", "mode_reverse": "Sistema existente (reconstruído do código)",
        "s_proposed": "proposta", "s_accepted": "aceita", "s_superseded": "substituída", "s_deprecated": "obsoleta",
        "s_rejected": "rejeitada", "s_hypothesis": "hipótese", "src_documented": "documentada", "src_inferred": "deduzida",
        "src_proposed": "proposta", "k_sync": "síncrona", "k_async": "assíncrona", "k_data": "dados", "legend": "Legenda",
        "diagnostics": "Diagnósticos da validação", "decs_short": "decisões", "date": "Data", "status": "Status",
        "source": "Origem", "zoom100": "Tamanho real", "zoomfit": "Ajustar à tela",
        "ty": {"person": "pessoa", "system": "sistema", "external": "sistema externo", "container": "container", "service": "serviço", "web": "aplicação web", "mobile": "app móvel", "gateway": "gateway", "db": "banco de dados", "queue": "fila", "cache": "cache", "storage": "armazenamento", "function": "função", "component": "componente"},
    },
    "en": {
        "overview": "Overview", "map": "Map", "decisions": "Decisions", "quality": "Quality",
        "summary": "Summary", "goals": "Goals", "non_goals": "Non-goals", "constraints": "Constraints",
        "assumptions": "Assumptions", "scale": "Expected scale", "risks": "Risks", "risk": "Risk",
        "prob": "Probability", "imp": "Impact", "mitig": "Mitigation", "related": "Related decisions",
        "to_confirm": "Hypotheses to confirm", "to_confirm_help": "Decisions inferred from the code with no record of why they were made. Confirm with whoever decided before treating them as fact.",
        "reviews": "Review triggers", "stats": "Decisions by status", "level": "Level", "open_level": "Open level",
        "click": "Click an element to see what it is and why it is this way.", "why": "Why it is this way",
        "no_dec": "No decision recorded for this element.", "see_dec": "See decision", "show_map": "Show on map",
        "context": "Context", "options": "Options considered", "option": "Option", "pros": "Pros", "cons": "Cons",
        "chosen": "Chosen", "decision": "Decision", "rationale": "Rationale", "consequences": "Consequences",
        "positive": "Positive", "negative": "Negative", "review": "Review when", "supersedes": "Supersedes",
        "superseded_by": "Superseded by", "evidence": "Evidence", "refs": "References", "copy_md": "Copy ADR (Markdown)",
        "copied": "Copied!", "all": "All", "search": "Search decisions…", "attr": "Attribute", "target": "Target",
        "priority": "Priority", "conflicts": "Trade-offs to explain", "conflicts_help": "Accepted decisions that hurt a high-priority attribute with no negative consequence recorded.",
        "matrix": "Decision impact on quality attributes", "net": "Net", "none": "Nothing recorded.",
        "tech": "Technology", "owner": "Owner", "detail": "Detail", "in": "Incoming", "out": "Outgoing",
        "theme": "Theme", "print": "Print", "export_svg": "Download SVG", "generated": "Generated by ArchBrief",
        "sources": "Sources", "mode_design": "New design", "mode_reverse": "Existing system (reconstructed from code)",
        "s_proposed": "proposed", "s_accepted": "accepted", "s_superseded": "superseded", "s_deprecated": "deprecated",
        "s_rejected": "rejected", "s_hypothesis": "hypothesis", "src_documented": "documented", "src_inferred": "inferred",
        "src_proposed": "proposed", "k_sync": "sync", "k_async": "async", "k_data": "data", "legend": "Legend",
        "diagnostics": "Validation diagnostics", "decs_short": "decisions", "date": "Date", "status": "Status",
        "source": "Source", "zoom100": "Actual size", "zoomfit": "Fit to screen",
        "ty": {"person": "person", "system": "system", "external": "external system", "container": "container", "service": "service", "web": "web app", "mobile": "mobile app", "gateway": "gateway", "db": "database", "queue": "queue", "cache": "cache", "storage": "storage", "function": "function", "component": "component"},
    },
}


# ---------------------------------------------------------------- helpers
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


def as_list(v):
    return v if isinstance(v, list) else []


def as_dict(v):
    return v if isinstance(v, dict) else {}


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def refs_of(x):
    return [str(r) for r in ([x] if isinstance(x, str) else as_list(x))]


def slug(s):
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "decisao"


def levels(m):
    return [lv for lv in as_list(m.get("levels")) if isinstance(lv, dict)]


def decisions(m):
    return [d for d in as_list(m.get("decisions")) if isinstance(d, dict) and d.get("id")]


# ---------------------------------------------------------------- validation
def validate(m, repo_root=None):
    ds = []
    if not isinstance(m, dict):
        return [diag("AB000", "error", "modelo", "O modelo deve ser um objeto JSON")]
    if m.get("schemaVersion") != 1:
        ds.append(diag("AB001", "error", "schemaVersion", "schemaVersion deve ser 1", repr(m.get("schemaVersion")),
                       'Use "schemaVersion": 1'))
    meta = as_dict(m.get("meta"))
    if not str(meta.get("title", "")).strip():
        ds.append(diag("AB001", "error", "meta.title", "Título ausente", fix="Preencha meta.title"))
    mode = meta.get("mode", "design")
    if mode not in ("design", "reverse"):
        ds.append(diag("AB019", "error", "meta.mode", "mode inválido", repr(mode), "Use design ou reverse"))
    if not str(as_dict(m.get("context")).get("summary", "")).strip():
        ds.append(diag("AB020", "warning", "context.summary", "Sem resumo do sistema",
                       fix="2-3 frases: o que o sistema faz, para quem e qual a principal força que molda a arquitetura"))
    quality = {str(q.get("id")): q for q in as_list(m.get("quality")) if isinstance(q, dict) and q.get("id")}
    for qid, q in quality.items():
        if str(q.get("priority", "média")).lower() not in PRIO:
            ds.append(diag("AB011", "error", f"quality {qid}", "Prioridade fora da escala", repr(q.get("priority")),
                           "Use alta, média ou baixa"))
    decs = decisions(m)
    dec_ids = {}
    for d in decs:
        did = str(d["id"])
        if did in dec_ids:
            ds.append(diag("AB007", "error", f"decisão {did}", "id de decisão duplicado"))
        dec_ids[did] = d
    lvls = levels(m)
    if not lvls:
        ds.append(diag("AB002", "error", "levels", "Nenhum nível no modelo",
                       fix="Crie ao menos o nível de contexto (kind: context)"))
    level_ids = [str(lv.get("id")) for lv in lvls]
    for lid in set(level_ids):
        if level_ids.count(lid) > 1:
            ds.append(diag("AB003", "error", f"nível {lid}", "id de nível duplicado"))
    linked = defaultdict(int)
    drilled = set()
    evid_items = []
    for li, lv in enumerate(lvls):
        lid = str(lv.get("id", f"#{li}"))
        if not lv.get("id"):
            ds.append(diag("AB019", "error", f"levels[{li}]", "Nível sem id"))
        nodes = [n for n in as_list(lv.get("nodes")) if isinstance(n, dict)]
        if not nodes:
            ds.append(diag("AB002", "error", f"nível {lid}", "Nível sem nós"))
        if len(nodes) > 30:
            ds.append(diag("AB018", "warning", f"nível {lid}", "Nível grande demais para leitura", f"{len(nodes)} nós",
                           "Agrupe elementos ou crie um nível de detalhe (drill)"))
        ids = set()
        for i, n in enumerate(nodes):
            nid = str(n.get("id", "")).strip()
            subj = f"{lid}/{nid or i}"
            if not nid:
                ds.append(diag("AB019", "error", subj, "Nó sem id"))
                continue
            if nid in ids:
                ds.append(diag("AB003", "error", subj, "id de nó duplicado no nível"))
            ids.add(nid)
            if n.get("type", "container") not in NODE_TYPES:
                ds.append(diag("AB019", "error", subj, "Tipo de nó inválido", repr(n.get("type")),
                               "Use um de: " + ", ".join(sorted(NODE_TYPES))))
            lab = str(n.get("label", ""))
            if not lab.strip():
                ds.append(diag("AB019", "error", subj, "Nó sem label"))
            elif len(lab) > 34:
                ds.append(diag("AB009", "warning", subj, "Label longo demais para o diagrama", f"{len(lab)} caracteres",
                               "Até 34 caracteres; use detail para o resto"))
            if n.get("drill"):
                drilled.add(str(n["drill"]))
                if str(n["drill"]) not in level_ids:
                    ds.append(diag("AB005", "error", subj, "drill aponta para nível inexistente", repr(n["drill"]),
                                   "Use o id de um nível existente"))
            for r in refs_of(n.get("decisions")):
                linked[r] += 1
                if r not in dec_ids:
                    ds.append(diag("AB006", "error", subj, "Referência a decisão inexistente", r,
                                   "Crie a decisão em decisions[] ou corrija o id"))
            if mode == "reverse" and not n.get("evidence") and n.get("type") not in ("person", "external"):
                ds.append(diag("AB017", "warning", subj, "Sistema existente: nó sem evidência no código",
                               fix="Adicione evidence: [\"caminho:linha\"] de onde o componente é definido"))
            evid_items.append((subj, n.get("evidence")))
        for i, e in enumerate(as_list(lv.get("edges"))):
            if not isinstance(e, dict):
                ds.append(diag("AB019", "error", f"{lid}/edges[{i}]", "Conexão inválida"))
                continue
            subj = f"{lid}/{e.get('from')}->{e.get('to')}"
            for end in ("from", "to"):
                if str(e.get(end)) not in ids:
                    ds.append(diag("AB004", "error", subj, f"Conexão com nó inexistente ({end})", repr(e.get(end)),
                                   "Os dois lados da conexão devem estar no mesmo nível"))
            if e.get("kind", "sync") not in EDGE_KINDS:
                ds.append(diag("AB019", "error", subj, "kind inválido", repr(e.get("kind")), "Use sync, async ou data"))
            for r in refs_of(e.get("decisions")):
                linked[r] += 1
                if r not in dec_ids:
                    ds.append(diag("AB006", "error", subj, "Referência a decisão inexistente", r,
                                   "Crie a decisão em decisions[] ou corrija o id"))
            evid_items.append((subj, e.get("evidence")))
    for li, lv in enumerate(lvls[1:], 1):
        if str(lv.get("id")) not in drilled:
            ds.append(diag("AB005", "warning", f"nível {lv.get('id')}", "Nível sem nó que leve até ele (drill)",
                           fix="Adicione drill: \"<id do nível>\" ao nó que ele detalha"))
    for d in decs:
        did, st, src = str(d["id"]), d.get("status", "proposed"), d.get("source")
        subj = f"decisão {did}"
        if st not in STATUSES:
            ds.append(diag("AB019", "error", subj, "status inválido", repr(st), "Use: " + ", ".join(sorted(STATUSES))))
        if src is not None and src not in SOURCES:
            ds.append(diag("AB019", "error", subj, "source inválido", repr(src), "Use documented, inferred ou proposed"))
        if not str(d.get("title", "")).strip():
            ds.append(diag("AB010", "error", subj, "Decisão sem título"))
        if src == "inferred" and st != "hypothesis":
            ds.append(diag("AB008", "error", subj, "Decisão deduzida do código não pode ter status diferente de hypothesis",
                           f"source=inferred, status={st}",
                           "Use status: hypothesis até alguém confirmar o porquê; então mude source para documented"))
        if mode == "reverse" and src is None:
            ds.append(diag("AB008", "warning", subj, "Sistema existente: decisão sem source",
                           fix="Declare source: documented (há registro) ou inferred (deduzida do código)"))
        opts = [o for o in as_list(d.get("options")) if isinstance(o, dict)]
        if st in ("accepted", "proposed") and len(opts) < 2:
            ds.append(diag("AB009", "warning", subj, "Menos de 2 opções consideradas",
                           f"{len(opts)} opção(ões)", "Registre ao menos uma alternativa e por que perdeu"))
        if st != "hypothesis" and not str(d.get("rationale", "")).strip():
            ds.append(diag("AB010", "warning", subj, "Decisão sem justificativa (rationale)"))
        if not str(d.get("decision", "")).strip():
            ds.append(diag("AB010", "error", subj, "Campo decision vazio", fix="Escreva em uma frase o que foi decidido"))
        for attr, val in as_dict(d.get("quality")).items():
            if attr not in quality:
                ds.append(diag("AB011", "error", subj, "Atributo de qualidade inexistente", attr,
                               "Declare o atributo em quality[] ou corrija o id"))
            if str(val) not in IMPACT:
                ds.append(diag("AB011", "error", subj, "Impacto fora da escala", f"{attr}={val!r}", "Use ++, +, 0, - ou --"))
        sup, supby = d.get("supersedes"), d.get("superseded_by")
        if sup and str(sup) not in dec_ids:
            ds.append(diag("AB012", "error", subj, "supersedes aponta para decisão inexistente", str(sup)))
        if supby and str(supby) not in dec_ids:
            ds.append(diag("AB012", "error", subj, "superseded_by aponta para decisão inexistente", str(supby)))
        if st == "superseded" and not supby:
            ds.append(diag("AB012", "error", subj, "Decisão substituída sem superseded_by",
                           fix="Informe qual decisão a substituiu"))
        if sup and str(sup) in dec_ids and str(dec_ids[str(sup)].get("superseded_by", "")) != did:
            ds.append(diag("AB012", "warning", subj, "Cadeia de substituição não é recíproca", str(sup),
                           f"Em {sup}, use status: superseded e superseded_by: {did}"))
        if st == "accepted":
            negs = as_list(as_dict(d.get("consequences")).get("negative"))
            for attr, val in as_dict(d.get("quality")).items():
                q = quality.get(attr)
                if q and IMPACT.get(str(val), 0) < 0 and PRIO.get(str(q.get("priority", "média")).lower(), 1) == 2 and not negs:
                    ds.append(diag("AB013", "warning", subj, "Prejudica atributo de prioridade alta sem consequência registrada",
                                   f"{attr}={val}", "Registre em consequences.negative o custo e como ele é contido"))
            if not d.get("review_trigger"):
                ds.append(diag("AB021", "info", subj, "Sem gatilho de revisão",
                               fix="Ex.: 'rever se o volume passar de 10 mil pedidos/min'"))
        if not linked.get(did) and st not in ("rejected", "superseded", "deprecated"):
            ds.append(diag("AB014", "warning", subj, "Decisão não ligada a nenhum elemento do mapa",
                           fix="Referencie-a em decisions[] do nó ou da conexão que ela molda"))
        evid_items.append((subj, d.get("evidence")))
    for i, r in enumerate(as_list(m.get("risks"))):
        if isinstance(r, dict):
            p, im = str(r.get("probability", "")).lower(), str(r.get("impact", "")).lower()
            if p not in LVL or im not in LVL:
                ds.append(diag("AB011", "error", f"risks[{i}]", "probability/impact fora da escala",
                               f"probability={p!r}, impact={im!r}", "Use baixa/média/alta"))
            for ref in refs_of(r.get("decisions")):
                if ref not in dec_ids:
                    ds.append(diag("AB006", "error", f"risks[{i}]", "Referência a decisão inexistente", ref))
    root = Path(repo_root).resolve() if repo_root else None
    for subj, ev in evid_items:
        for ref in refs_of(ev):
            mt = EVID.match(ref)
            if not mt:
                ds.append(diag("AB015", "warning", subj, "Evidência fora do formato caminho:linha", repr(ref),
                               "Use src/arquivo.ts:42 ou src/arquivo.ts:40-58"))
                continue
            if root:
                f = (root / mt["path"]).resolve()
                if (root not in f.parents) or not f.is_file():
                    ds.append(diag("AB016", "error", subj, "Arquivo da evidência não existe no repositório", ref,
                                   "Corrija o caminho ou remova a evidência"))
                    continue
                total = sum(1 for _ in f.open(encoding="utf-8", errors="ignore"))
                lo, hi = int(mt["a"]), int(mt["b"] or mt["a"])
                if lo < 1 or hi > total or lo > hi:
                    ds.append(diag("AB016", "error", subj, "Linhas da evidência fora do arquivo",
                                   f"{ref} (arquivo tem {total} linhas)", "Releia o arquivo e corrija as linhas"))
    return ds


# ---------------------------------------------------------------- layout (por nível)
def layout(nodes, edges, direction="auto"):
    ids = [str(n["id"]) for n in nodes]
    out = defaultdict(list)
    for i, e in enumerate(edges):
        if str(e.get("from")) in ids and str(e.get("to")) in ids:
            out[str(e["from"])].append((i, str(e["to"])))
    inc = defaultdict(int)
    for u in out:
        for _, v in out[u]:
            inc[v] += 1
    roots = [i for i in ids if any(n.get("type") == "person" and str(n["id"]) == i for n in nodes)] or \
            [i for i in ids if not inc[i]] or ids[:1]
    color, back = {}, set()
    for root in roots + ids:
        if root in color:
            continue
        stack = [(root, iter(out[root]))]
        color[root] = 1
        while stack:
            u, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[u] = 2
                stack.pop()
                continue
            ei, v = nxt
            if color.get(v) == 1:
                back.add(ei)
            elif v not in color:
                color[v] = 1
                stack.append((v, iter(out[v])))
    fwd = defaultdict(list)
    deg = defaultdict(int)
    for u in out:
        for ei, v in out[u]:
            if ei not in back:
                fwd[u].append(v)
                deg[v] += 1
    layer = {i: 0 for i in ids}
    q = deque([i for i in ids if deg[i] == 0])
    while q:
        u = q.popleft()
        for v in fwd[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            deg[v] -= 1
            if deg[v] == 0:
                q.append(v)
    nl = max(layer.values()) + 1 if layer else 1
    L = [[] for _ in range(nl)]
    for i in ids:
        L[layer[i]].append(i)
    pos = {i: k for row in L for k, i in enumerate(row)}
    preds = defaultdict(list)
    for u, vs in fwd.items():
        for v in vs:
            preds[v].append(u)
    for _ in range(4):
        for row in L[1:]:
            row.sort(key=lambda i: sum(pos[p] for p in preds[i]) / len(preds[i]) if preds[i] else pos[i])
            for k, i in enumerate(row):
                pos[i] = k
        for row in reversed(L[:-1]):
            row.sort(key=lambda i: sum(pos[s] for s in fwd[i]) / len(fwd[i]) if fwd[i] else pos[i])
            for k, i in enumerate(row):
                pos[i] = k
    maxn = max(len(r) for r in L)
    tb = direction == "TB" or (direction == "auto" and nl > 4)
    xy = {}
    if tb:
        W = PAD * 2 + maxn * NW + (maxn - 1) * TB_GX + 120
        H = PAD * 2 + nl * NH + (nl - 1) * TB_GY
        for li, row in enumerate(L):
            tot = len(row) * NW + (len(row) - 1) * TB_GX
            x0 = 60 + (W - 120 - tot) / 2
            for k, i in enumerate(row):
                xy[i] = (x0 + k * (NW + TB_GX), PAD + li * (NH + TB_GY))
    else:
        H = PAD * 2 + maxn * NH + (maxn - 1) * GY + 40
        W = PAD * 2 + nl * NW + (nl - 1) * GX
        for li, row in enumerate(L):
            tot = len(row) * NH + (len(row) - 1) * GY
            y0 = (H - 40 - tot) / 2
            for k, i in enumerate(row):
                xy[i] = (PAD + li * (NW + GX), y0 + k * (NH + GY))
    return xy, W, H, back, tb


# ---------------------------------------------------------------- render
def shape(n, x, y, ndec):
    t = n.get("type", "container")
    w, h = NW, NH
    cls = f"n n-{t}"
    if t == "db":
        s = (f'<path class="{cls}" d="M{x},{y + 10} a{w / 2},10 0 0,1 {w},0 v{h - 20} a{w / 2},10 0 0,1 {-w},0 z"/>'
             f'<path class="n-line" d="M{x},{y + 10} a{w / 2},10 0 0,0 {w},0"/>')
    elif t == "person":
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="22"/>'
             f'<circle class="n-icon" cx="{x + 20}" cy="{y + h / 2 - 8}" r="6"/>'
             f'<path class="n-icon" d="M{x + 10},{y + h / 2 + 13} a10,9 0 0,1 20,0"/>')
    elif t == "queue":
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
             f'<line class="n-line" x1="{x + w - 14}" y1="{y}" x2="{x + w - 14}" y2="{y + h}"/>'
             f'<line class="n-line" x1="{x + w - 24}" y1="{y}" x2="{x + w - 24}" y2="{y + h}"/>')
    elif t in ("web", "mobile"):
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
             f'<line class="n-line" x1="{x}" y1="{y + 12}" x2="{x + w}" y2="{y + 12}"/>')
    elif t == "cache":
        s = (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/>'
             f'<path class="n-line" d="M{x + w - 22},{y + 8} l-6,10 h6 l-6,10"/>')
    elif t == "gateway":
        s = f'<polygon class="{cls}" points="{x + 14},{y} {x + w - 14},{y} {x + w},{y + h / 2} {x + w - 14},{y + h} {x + 14},{y + h} {x},{y + h / 2}"/>'
    else:
        s = f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{10 if t in ("system", "external") else 6}"/>'
    label = str(n.get("label", n["id"]))
    tech = str(n.get("tech", "") or n.get("sublabel", ""))
    tx = x + w / 2 + (8 if t == "person" else 0)
    if tech:
        txt = (f'<text class="lbl" x="{tx}" y="{y + h / 2 - 4}">{esc(label)}</text>'
               f'<text class="sub" x="{tx}" y="{y + h / 2 + 14}">[{esc(tech[:30])}]</text>')
    else:
        txt = f'<text class="lbl" x="{tx}" y="{y + h / 2 + 5}">{esc(label)}</text>'
    badge = ""
    if ndec:
        badge = (f'<g class="badge"><circle cx="{x + w - 4}" cy="{y + 4}" r="11"/>'
                 f'<text x="{x + w - 4}" y="{y + 8}">{ndec}</text></g>')
    drill = ""
    if n.get("drill"):
        drill = f'<text class="drill" x="{x + 10}" y="{y + h - 8}">⤵</text>'
    return (f'<g class="node" data-id="{esc(n["id"])}" tabindex="0" role="button" aria-label="{esc(label)}">'
            f'{s}{txt}{badge}{drill}</g>')


def edge_svg(i, e, xy, back, tb, li=0):
    a, b = xy[str(e["from"])], xy[str(e["to"])]
    kind = e.get("kind", "sync")
    if tb:
        if i in back or b[1] <= a[1]:
            left = a[0] < b[0]
            if left:
                x1, y1, x2, y2 = a[0], a[1] + NH / 2, b[0], b[1] + NH / 2
                dx = min(x1, x2) - 50
                d = f"M{x1},{y1} C{dx},{y1} {dx},{y2} {x2 - 2},{y2}"
            else:
                x1, y1, x2, y2 = a[0] + NW, a[1] + NH / 2, b[0] + NW, b[1] + NH / 2
                dx = max(x1, x2) + 50
                d = f"M{x1},{y1} C{dx},{y1} {dx},{y2} {x2 + 2},{y2}"
            lx, ly = dx + (8 if left else -8), (y1 + y2) / 2
        else:
            x1, y1, x2, y2 = a[0] + NW / 2, a[1] + NH, b[0] + NW / 2, b[1]
            my = (y1 + y2) / 2
            d = f"M{x1},{y1} C{x1},{my} {x2},{my} {x2},{y2 - 2}"
            lx, ly = (x1 + x2) / 2, my
        maxc = 26
    else:
        if i in back or b[0] <= a[0]:
            x1, y1, x2, y2 = a[0] + NW / 2, a[1] + NH, b[0] + NW / 2, b[1] + NH
            dy = max(y1, y2) + 46
            d = f"M{x1},{y1} C{x1},{dy} {x2},{dy} {x2},{y2 + 2}"
            lx, ly = (x1 + x2) / 2, dy - 10
        else:
            x1, y1, x2, y2 = a[0] + NW, a[1] + NH / 2, b[0], b[1] + NH / 2
            mx = (x1 + x2) / 2
            d = f"M{x1},{y1} C{mx},{y1} {mx},{y2} {x2 - 2},{y2}"
            lx, ly = mx, (y1 + y2) / 2
        maxc = int((GX - 14) / 6.6)
    full = " · ".join(str(x) for x in (e.get("label"), e.get("tech")) if x)
    lt = ""
    if full:
        lab = full if len(full) <= maxc else full[:maxc - 1] + "…"
        wl = 6.6 * len(lab) + 12
        lt = (f'<rect class="elbg" x="{lx - wl / 2}" y="{ly - 10}" width="{wl}" height="18" rx="4"/>'
              f'<text class="elbl" x="{lx}" y="{ly + 3}">{esc(lab)}</text>')
    nd = len(refs_of(e.get("decisions")))
    return (f'<g class="edge e-{kind}{" has-dec" if nd else ""}" data-i="{i}" tabindex="0"><title>{esc(full or kind)}</title>'
            f'<path class="hit" d="{d}"/><path class="ln" d="{d}" marker-end="url(#arr-{kind}-{li})"/>{lt}</g>')


def table(headers, rows, t):
    if not rows:
        return f'<p class="muted">{esc(t["none"])}</p>'
    h = "".join(f"<th>{esc(x)}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def ul(items):
    return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"


def adr_markdown(d, m, t):
    q = {str(x.get("id")): x for x in as_list(m.get("quality")) if isinstance(x, dict)}
    st = d.get("status", "proposed")
    lines = [f"<!-- archbrief:{d['id']} -->", f"# {d['id']}: {d.get('title', '')}", "",
             f"- **{t['status']}:** {t.get('s_' + st, st)}"]
    if d.get("source"):
        lines.append(f"- **{t['source']}:** {t.get('src_' + d['source'], d['source'])}")
    if d.get("date"):
        lines.append(f"- **{t['date']}:** {d['date']}")
    if d.get("supersedes"):
        lines.append(f"- **{t['supersedes']}:** {d['supersedes']}")
    if d.get("superseded_by"):
        lines.append(f"- **{t['superseded_by']}:** {d['superseded_by']}")
    if d.get("context"):
        lines += ["", f"## {t['context']}", "", str(d["context"])]
    opts = [o for o in as_list(d.get("options")) if isinstance(o, dict)]
    if opts:
        lines += ["", f"## {t['options']}", ""]
        for o in opts:
            lines.append(f"### {o.get('name', '')}" + (f" ({t['chosen'].lower()})" if o.get("chosen") else ""))
            for p in as_list(o.get("pros")):
                lines.append(f"- ✅ {p}")
            for c in as_list(o.get("cons")):
                lines.append(f"- ❌ {c}")
            lines.append("")
    lines += [f"## {t['decision']}", "", str(d.get("decision", ""))]
    if d.get("rationale"):
        lines += ["", f"## {t['rationale']}", "", str(d["rationale"])]
    cons = as_dict(d.get("consequences"))
    if cons:
        lines += ["", f"## {t['consequences']}", ""]
        lines += [f"- ✅ {x}" for x in as_list(cons.get("positive"))] + [f"- ❌ {x}" for x in as_list(cons.get("negative"))]
    qi = as_dict(d.get("quality"))
    if qi:
        lines += ["", f"## {t['quality']}", ""] + [f"- {q.get(k, {}).get('name', k)}: {v}" for k, v in qi.items()]
    if d.get("review_trigger"):
        lines += ["", f"## {t['review']}", "", str(d["review_trigger"])]
    if refs_of(d.get("evidence")):
        lines += ["", f"## {t['evidence']}", ""] + [f"- `{x}`" for x in refs_of(d.get("evidence"))]
    if as_list(d.get("references")):
        lines += ["", f"## {t['refs']}", ""] + [f"- {x}" for x in d["references"]]
    return "\n".join(lines) + "\n"


def render(m, diags):
    meta = as_dict(m.get("meta"))
    lang = "en" if str(meta.get("lang", "pt-BR")).lower().startswith("en") else "pt-BR"
    t = T[lang]
    ctx = as_dict(m.get("context"))
    decs = decisions(m)
    dmap = {str(d["id"]): d for d in decs}
    quality = [q for q in as_list(m.get("quality")) if isinstance(q, dict) and q.get("id")]
    direction = str(meta.get("direction", "auto")).upper() if meta.get("direction") else "auto"
    direction = {"AUTO": "auto"}.get(direction, direction)

    def stpill(st):
        return f'<span class="pill s-{esc(st)}">{esc(t.get("s_" + st, st))}</span>'

    # mapa: um SVG por nível
    lvls = levels(m)
    where = defaultdict(list)  # decisão -> [(nível, tipo, id)]
    svgs, crumbs = [], []
    for li, lv in enumerate(lvls):
        lid = str(lv["id"])
        nodes = [n for n in as_list(lv.get("nodes")) if isinstance(n, dict) and n.get("id")]
        edges = [e for e in as_list(lv.get("edges")) if isinstance(e, dict)]
        xy, W, H, back, tb = layout(nodes, edges, direction)
        defs = "".join(f'<marker id="arr-{k}-{li}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                       f'orient="auto-start-reverse"><path class="m-{k}" d="M0,0 L10,5 L0,10 z"/></marker>' for k in EDGE_KINDS)
        es = "".join(edge_svg(i, e, xy, back, tb, li) for i, e in enumerate(edges)
                     if str(e.get("from")) in xy and str(e.get("to")) in xy)
        ns = "".join(shape(n, *xy[str(n["id"])], len(refs_of(n.get("decisions")))) for n in nodes)
        svgs.append(f'<div class="lv" data-lv="{esc(lid)}" {"" if li == 0 else "hidden"}>'
                    f'<svg class="dia" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
                    f'role="img" aria-label="{esc(lv.get("name", lid))}"><defs>{defs}</defs><g>{es}</g><g>{ns}</g></svg></div>')
        crumbs.append(f'<button class="crumb" data-lv="{esc(lid)}" aria-pressed="{"true" if li == 0 else "false"}">'
                      f'{esc(lv.get("name", lid))}</button>')
        for n in nodes:
            for r in refs_of(n.get("decisions")):
                where[r].append([lid, "n", str(n["id"])])
        for i, e in enumerate(edges):
            for r in refs_of(e.get("decisions")):
                where[r].append([lid, "e", i])
    legend = "".join(f'<span><i class="lg lg-{k}"></i>{esc(t["k_" + k])}</span>' for k in ("sync", "async", "data"))
    map_html = (f'<div class="toolbar"><span class="muted">{esc(t["level"])}:</span>{"".join(crumbs)}<span class="sp"></span>'
                f'<span class="legend">{legend}</span><button class="btn" id="zoom">{esc(t["zoom100"])}</button>'
                f'<button class="btn" id="svgdl">{esc(t["export_svg"])}</button></div>'
                f'<div class="mapwrap"><div class="canvas fit">{"".join(svgs)}</div>'
                f'<aside id="panel" aria-live="polite"><p class="muted">{esc(t["click"])}</p></aside></div>')

    # decisões
    cards = []
    for d in decs:
        did, st = str(d["id"]), d.get("status", "proposed")
        opts = [o for o in as_list(d.get("options")) if isinstance(o, dict)]
        otab = table([t["option"], t["pros"], t["cons"], ""],
                     [[f"<strong>{esc(o.get('name'))}</strong>", ul(as_list(o.get("pros"))), ul(as_list(o.get("cons"))),
                       f'<span class="pill s-accepted">{esc(t["chosen"])}</span>' if o.get("chosen") else ""] for o in opts], t) if opts else ""
        cons = as_dict(d.get("consequences"))
        qchips = "".join(f'<span class="qc q{IMPACT.get(str(v), 0)}">{esc(next((q.get("name") for q in quality if q.get("id") == k), k))} {esc(v)}</span>'
                         for k, v in as_dict(d.get("quality")).items())
        links = []
        for key, lab in (("supersedes", "supersedes"), ("superseded_by", "superseded_by")):
            if d.get(key):
                links.append(f'{esc(t[lab])}: <a href="#adr-{esc(d[key])}" class="declink" data-dec="{esc(d[key])}">{esc(d[key])}</a>')
        src = d.get("source")
        body = (f'<p class="dline"><strong>{esc(t["decision"])}:</strong> {esc(d.get("decision"))}</p>'
                + (f'<h4>{esc(t["context"])}</h4><p>{esc(d["context"])}</p>' if d.get("context") else "")
                + (f'<h4>{esc(t["options"])}</h4>{otab}' if otab else "")
                + (f'<h4>{esc(t["rationale"])}</h4><p>{esc(d["rationale"])}</p>' if d.get("rationale") else "")
                + (('<div class="grid2">' + "".join(f'<div><h4>{esc(t[k])}</h4>{ul(as_list(cons.get(k)))}</div>'
                                                     for k in ("positive", "negative") if as_list(cons.get(k))) + "</div>")
                   if any(as_list(cons.get(k)) for k in ("positive", "negative")) else "")
                + (f'<p>{qchips}</p>' if qchips else "")
                + (f'<p><strong>{esc(t["review"])}:</strong> {esc(d["review_trigger"])}</p>' if d.get("review_trigger") else "")
                + (f'<p>{" · ".join(links)}</p>' if links else "")
                + (f'<p><strong>{esc(t["evidence"])}:</strong> ' + ", ".join(f"<code>{esc(x)}</code>" for x in refs_of(d.get("evidence"))) + "</p>"
                   if refs_of(d.get("evidence")) else "")
                + (f'<p><strong>{esc(t["refs"])}:</strong> ' + ", ".join(esc(x) for x in as_list(d.get("references"))) + "</p>"
                   if as_list(d.get("references")) else ""))
        actions = (f'<div class="row">' + (f'<button class="btn" data-showmap="{esc(did)}">{esc(t["show_map"])}</button>' if where.get(did) else "")
                   + f'<button class="btn" data-copyadr="{esc(did)}">{esc(t["copy_md"])}</button></div>')
        cards.append(f'<article class="card adr" id="adr-{esc(did)}" data-status="{esc(st)}" data-text="{esc((did + " " + str(d.get("title", "")) + " " + str(d.get("decision", ""))).lower())}">'
                     f'<header><code>{esc(did)}</code> <h3>{esc(d.get("title"))}</h3> {stpill(st)}'
                     + (f' <span class="pill src-{esc(src)}">{esc(t.get("src_" + src, src))}</span>' if src else "")
                     + (f' <span class="muted">{esc(d.get("date"))}</span>' if d.get("date") else "")
                     + f'</header>{body}{actions}</article>')
    counts = defaultdict(int)
    for d in decs:
        counts[d.get("status", "proposed")] += 1
    filt = (f'<button class="chip" data-filter="" aria-pressed="true">{esc(t["all"])} ({len(decs)})</button>'
            + "".join(f'<button class="chip" data-filter="{s}" aria-pressed="false">{esc(t["s_" + s])} ({counts[s]})</button>'
                      for s in ("accepted", "proposed", "hypothesis", "superseded", "deprecated", "rejected") if counts[s]))
    dec_html = (f'<div class="toolbar">{filt}<span class="sp"></span><input type="search" id="q" placeholder="{esc(t["search"])}"></div>'
                + "".join(cards))

    # qualidade
    qhead = [t["decision"]] + [f'{q.get("name", q["id"])} ({q.get("priority", "média")})' for q in quality]
    active = [d for d in decs if d.get("status") not in ("superseded", "rejected", "deprecated")]
    qrows, net = [], defaultdict(int)
    for d in active:
        cells = [f'<a href="#adr-{esc(d["id"])}" class="declink" data-dec="{esc(d["id"])}"><code>{esc(d["id"])}</code></a> {esc(d.get("title"))} {stpill(d.get("status", "proposed"))}']
        qi = as_dict(d.get("quality"))
        for q in quality:
            v = str(qi.get(q["id"], ""))
            net[q["id"]] += IMPACT.get(v, 0)
            cells.append(f'<span class="qc q{IMPACT.get(v, 0)}">{esc(v)}</span>' if v else "")
        qrows.append(cells)
    if quality and qrows:
        qrows.append([f"<strong>{esc(t['net'])}</strong>"] + [f'<strong class="qc q{max(-2, min(2, net[q["id"]]))}">{net[q["id"]]:+d}</strong>' for q in quality])
    conflicts = [x for x in diags if x["code"] == "AB013"]
    q_html = (f'<div class="card"><h2>{esc(t["quality"])}</h2>' + table([t["attr"], t["target"], t["priority"]],
              [[esc(q.get("name", q["id"])), esc(q.get("target")), esc(q.get("priority", "média"))] for q in quality], t) + "</div>"
              f'<div class="card"><h3>{esc(t["matrix"])}</h3>' + table(qhead, qrows, t) + "</div>"
              f'<div class="card"><h3>{esc(t["conflicts"])}</h3><p class="muted">{esc(t["conflicts_help"])}</p>'
              + (ul([f"{c['subject']}: {c.get('evidence', '')}" for c in conflicts]) if conflicts else f'<p class="muted">{esc(t["none"])}</p>') + "</div>")

    # visão geral
    hyps = [d for d in decs if d.get("status") == "hypothesis"]
    risks = [r for r in as_list(m.get("risks")) if isinstance(r, dict)]
    mode = meta.get("mode", "design")
    stats = "".join(f'<div class="stat s-{s}"><strong>{counts[s]}</strong><span>{esc(t["s_" + s])}</span></div>'
                    for s in ("accepted", "proposed", "hypothesis", "superseded") if counts[s] or s in ("accepted", "proposed"))
    ov = [f'<div class="card lead"><p class="muted">{esc(t["mode_" + ("reverse" if mode == "reverse" else "design")])}</p>'
          f'<h2>{esc(t["summary"])}</h2><p>{esc(ctx.get("summary", t["none"]))}</p></div>',
          f'<div class="stats">{stats}</div>']
    grid = []
    for key in ("goals", "non_goals", "constraints", "assumptions"):
        if as_list(ctx.get(key)):
            grid.append(f'<div class="card"><h3>{esc(t[key])}</h3>{ul(ctx[key])}</div>')
    if ctx.get("scale"):
        grid.append(f'<div class="card"><h3>{esc(t["scale"])}</h3><p>{esc(ctx["scale"])}</p></div>')
    if grid:
        ov.append(f'<div class="grid2">{"".join(grid)}</div>')
    if hyps:
        ov.append(f'<div class="card warn"><h3>{esc(t["to_confirm"])} ({len(hyps)})</h3><p class="muted">{esc(t["to_confirm_help"])}</p><ul>'
                  + "".join(f'<li><a href="#adr-{esc(d["id"])}" class="declink" data-dec="{esc(d["id"])}">{esc(d["id"])}</a> {esc(d.get("title"))}</li>' for d in hyps)
                  + "</ul></div>")
    if risks:
        ov.append(f'<div class="card"><h3>{esc(t["risks"])}</h3>' + table(
            [t["risk"], t["prob"], t["imp"], t["mitig"], t["related"]],
            [[esc(r.get("risk")), esc(r.get("probability")), esc(r.get("impact")), esc(r.get("mitigation")),
              " ".join(f'<a href="#adr-{esc(x)}" class="declink" data-dec="{esc(x)}">{esc(x)}</a>' for x in refs_of(r.get("decisions")))]
             for r in risks], t) + "</div>")
    trig = [d for d in active if d.get("review_trigger")]
    if trig:
        ov.append(f'<div class="card"><h3>{esc(t["reviews"])}</h3><ul>' + "".join(
            f'<li><a href="#adr-{esc(d["id"])}" class="declink" data-dec="{esc(d["id"])}">{esc(d["id"])}</a>: {esc(d["review_trigger"])}</li>' for d in trig) + "</ul></div>")
    sev = {"error": "ERR", "warning": "AVISO" if lang == "pt-BR" else "WARN", "info": "INFO"}
    ov.append(f'<details class="card"><summary>{esc(t["diagnostics"])} ({len(diags)})</summary>' + table(
        ["code", "", "subject", "message"],
        [[f"<code>{esc(x['code'])}</code>", esc(sev[x["severity"]]), esc(x["subject"]), esc(x["message"])] for x in diags], t) + "</details>")

    tabs = [("overview", "".join(ov)), ("map", map_html), ("decisions", dec_html), ("quality", q_html)]
    nav = "".join(f'<button role="tab" id="t-{k}" aria-controls="p-{k}" aria-selected="{"true" if i == 0 else "false"}">{esc(t[k])}</button>'
                  for i, (k, _) in enumerate(tabs))
    panels = "".join(f'<section role="tabpanel" id="p-{k}" aria-labelledby="t-{k}" {"" if i == 0 else "hidden"}>'
                     f'<h2 class="ponly">{esc(t[k])}</h2>{v}</section>' for i, (k, v) in enumerate(tabs))
    data = {"t": t, "title": meta.get("title", "archbrief"),
            "levels": {str(lv["id"]): {"name": lv.get("name", lv["id"]),
                                        "nodes": {str(n["id"]): n for n in as_list(lv.get("nodes")) if isinstance(n, dict) and n.get("id")},
                                        "edges": [e for e in as_list(lv.get("edges")) if isinstance(e, dict)]} for lv in lvls},
            "decisions": {k: {"id": k, "title": v.get("title"), "status": v.get("status", "proposed"),
                              "decision": v.get("decision"), "source": v.get("source")} for k, v in dmap.items()},
            "where": where, "md": {k: adr_markdown(v, m, t) for k, v in dmap.items()}}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    status = f'<span class="pill">{esc(meta.get("status"))}</span>' if meta.get("status") else ""
    sub = " · ".join(esc(x) for x in (meta.get("subtitle"), meta.get("owner"), meta.get("date")) if x)
    srcs = ", ".join(esc(s) for s in as_list(meta.get("sources")))
    return PAGE.format(lang=lang, title=esc(meta.get("title")), sub=sub, status=status, nav=nav, panels=panels,
                       data=blob, css=CSS, js=JS, gen=esc(t["generated"]) + f" {VERSION}",
                       srcs=(f' · {esc(t["sources"])}: {srcs}' if srcs else ""), theme=esc(t["theme"]), printl=esc(t["print"]))


PAGE = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="generator" content="ArchBrief"><title>{title}</title><style>{css}</style></head>
<body><header><div><h1>{title} {status}</h1><p class="muted">{sub}</p></div>
<div class="hbtn"><button class="btn" id="theme">{theme}</button><button class="btn" onclick="window.print()">{printl}</button></div></header>
<nav role="tablist">{nav}</nav><main>{panels}</main>
<footer class="muted">{gen}{srcs}</footer>
<script type="application/json" id="ab-data">{data}</script><script>{js}</script></body></html>"""

CSS = """
:root{--bg:#f7f7f5;--fg:#1d1f21;--mut:#6b7075;--card:#fff;--bd:#e3e3df;--acc:#1f6feb;--sync:#1f6feb;--async:#7a7f85;--data:#8250df;
--node:#fff;--nodebd:#9aa0a6;--person:#eefbf1;--sys:#eaf3ff;--ext:#f3f3f3;--db:#eaf3ff;--hl:#ffb000;--ok:#1a7f37;--warn:#9a6700;--bad:#cf222e}
[data-theme=dark]{--bg:#0f1115;--fg:#e6e6e6;--mut:#9aa0a6;--card:#171a20;--bd:#2a2f37;--acc:#58a6ff;--sync:#58a6ff;--async:#8b949e;--data:#bc8cff;
--node:#1d2129;--nodebd:#4b525c;--person:#13261a;--sys:#132238;--ext:#22262d;--db:#132238;--hl:#e3b341;--ok:#3fb950;--warn:#d29922;--bad:#f85149}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
body>header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;padding:20px 28px 8px}
h1{font-size:22px;margin:0}h2{font-size:18px;margin:0 0 8px}h3{font-size:15px;margin:0}h4{font-size:13px;margin:12px 0 4px;color:var(--mut);text-transform:uppercase;letter-spacing:.03em}
.muted{color:var(--mut)}nav{display:flex;gap:4px;padding:0 28px;border-bottom:1px solid var(--bd)}
nav button{background:none;border:0;border-bottom:3px solid transparent;padding:10px 14px;font:inherit;color:var(--mut);cursor:pointer}
nav button[aria-selected=true]{color:var(--fg);border-color:var(--acc);font-weight:600}
main{padding:20px 28px}section{max-width:1240px}.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px 18px;margin:0 0 14px}
.card.warn{border-left:4px solid var(--warn)}.lead p{font-size:17px;margin:0}.lead p.muted{font-size:13px;margin-bottom:4px}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}.grid2 .card{margin:0}
.stats{display:flex;gap:12px;margin:0 0 14px;flex-wrap:wrap}.stat{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:10px 16px;min-width:120px}
.stat strong{display:block;font-size:24px}.stat span{color:var(--mut);font-size:13px}
.tw{overflow-x:auto}table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:7px 9px;border-bottom:1px solid var(--bd);vertical-align:top}
th{font-size:13px;color:var(--mut);font-weight:600}td ul{margin:0;padding-left:16px}
.pill{display:inline-block;font-size:12px;padding:1px 8px;border-radius:99px;border:1px solid var(--bd);background:var(--bg);white-space:nowrap}
.s-accepted{color:var(--ok);border-color:var(--ok)}.s-proposed{color:var(--acc);border-color:var(--acc)}.s-hypothesis{color:var(--warn);border-color:var(--warn);border-style:dashed}
.s-superseded,.s-deprecated,.s-rejected{color:var(--mut);text-decoration:line-through}.src-inferred{color:var(--warn)}
.btn,.chip,.crumb{font:inherit;font-size:13px;padding:5px 11px;border:1px solid var(--bd);background:var(--card);color:var(--fg);border-radius:7px;cursor:pointer}
.btn:hover,.chip:hover,.crumb:hover{border-color:var(--acc)}[aria-pressed=true]{background:var(--acc);color:#fff;border-color:var(--acc)}
.row{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}.hbtn{display:flex;gap:8px}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:12px;font-size:13px}.sp{flex:1}
.toolbar input{font:inherit;padding:5px 10px;border:1px solid var(--bd);border-radius:7px;background:var(--card);color:var(--fg);min-width:220px}
.legend{display:flex;gap:10px;color:var(--mut)}.lg{display:inline-block;width:22px;border-top:2px solid;vertical-align:middle;margin-right:4px}
.lg-sync{border-color:var(--sync)}.lg-async{border-color:var(--async);border-top-style:dashed}.lg-data{border-color:var(--data);border-top-style:dotted}
.mapwrap{display:grid;grid-template-columns:1fr 340px;gap:14px}@media(max-width:960px){.mapwrap{grid-template-columns:1fr}}
.canvas{overflow:auto;background:var(--card);border:1px solid var(--bd);border-radius:10px;max-height:80vh}.canvas.fit svg{max-width:100%;height:auto}
#panel{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px;font-size:14px;align-self:start;max-height:80vh;overflow:auto}
#panel .dc{border:1px solid var(--bd);border-radius:8px;padding:8px 10px;margin:8px 0}#panel .dc p{margin:4px 0}
.n{fill:var(--node);stroke:var(--nodebd);stroke-width:1.5}.n-person{fill:var(--person)}.n-system{fill:var(--sys);stroke-width:2}
.n-external{fill:var(--ext);stroke-dasharray:5 4}.n-db{fill:var(--db)}.n-line{fill:none;stroke:var(--nodebd);stroke-width:1.5}
.n-icon{fill:none;stroke:var(--fg);stroke-width:1.6}svg text{font-family:system-ui,sans-serif}
.lbl{font-size:13px;font-weight:600;text-anchor:middle;fill:var(--fg)}.sub{font-size:11px;text-anchor:middle;fill:var(--mut)}
.badge circle{fill:var(--hl)}.badge text{font-size:11px;font-weight:700;text-anchor:middle;fill:#111}.drill{font-size:14px;fill:var(--acc)}
.node{cursor:pointer;outline:none}.node:focus .n,.node:hover .n{stroke:var(--acc);stroke-width:2.5}
.edge{cursor:pointer;outline:none}.edge .hit{fill:none;stroke:transparent;stroke-width:14}.edge .ln{fill:none;stroke-width:2}
.e-sync .ln{stroke:var(--sync)}.e-async .ln{stroke:var(--async);stroke-dasharray:7 5}.e-data .ln{stroke:var(--data);stroke-dasharray:2 4}
.has-dec .ln{stroke-width:2.6}.m-sync{fill:var(--sync)}.m-async{fill:var(--async)}.m-data{fill:var(--data)}
.elbg{fill:var(--card);stroke:var(--bd)}.elbl{font-size:11px;text-anchor:middle;fill:var(--fg)}
.dim .node,.dim .edge{opacity:.18}.dim .on{opacity:1}.on .n{stroke:var(--hl);stroke-width:3.5}.on.edge .ln{stroke:var(--hl);stroke-width:3.5}
.sel .n{stroke:var(--acc);stroke-width:3}
.adr header{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.adr header h3{font-size:16px}.adr .dline{font-size:15px;margin:10px 0}
.adr:target,.adr.flash{outline:3px solid var(--hl)}.qc{display:inline-block;min-width:28px;text-align:center;font-size:12px;font-weight:700;padding:1px 6px;border-radius:5px;margin:2px}
.q2{background:rgba(26,127,55,.22)}.q1{background:rgba(26,127,55,.12)}.q0{background:rgba(127,127,127,.12)}.q-1{background:rgba(207,34,46,.14)}.q-2{background:rgba(207,34,46,.28)}
details summary{cursor:pointer;font-weight:600}.ponly{display:none}footer{padding:10px 28px 30px;font-size:12px}a{color:var(--acc)}
@media print{nav,.btn,.chip,.toolbar,.hbtn,#panel{display:none!important}section[hidden],.lv[hidden]{display:block!important}.ponly{display:block;margin-top:18px}
.mapwrap{display:block}.canvas{max-height:none;overflow:visible;border:0}body{background:#fff}.card{break-inside:avoid}svg{max-width:100%;height:auto}.adr[hidden]{display:block!important}}
"""

JS = r"""
(function(){
const D=JSON.parse(document.getElementById('ab-data').textContent),t=D.t,root=document.documentElement;
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
try{const s=localStorage.getItem('ab-theme');if(s)root.dataset.theme=s;else if(matchMedia('(prefers-color-scheme: dark)').matches)root.dataset.theme='dark'}catch(e){}
document.getElementById('theme').onclick=()=>{root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('ab-theme',root.dataset.theme)}catch(e){}};
const tabs=[...document.querySelectorAll('[role=tab]')];
function sel(id){const b=document.getElementById('t-'+id);if(!b)return;tabs.forEach(x=>{const on=x===b;x.setAttribute('aria-selected',on);document.getElementById(x.getAttribute('aria-controls')).hidden=!on})}
tabs.forEach((b,i)=>{b.onclick=()=>sel(b.id.slice(2));b.onkeydown=e=>{if(e.key==='ArrowRight'){const n=tabs[(i+1)%tabs.length];sel(n.id.slice(2));n.focus()}if(e.key==='ArrowLeft'){const n=tabs[(i-1+tabs.length)%tabs.length];sel(n.id.slice(2));n.focus()}}});
let cur=Object.keys(D.levels)[0];
function lvEl(id){return document.querySelector(`.lv[data-lv="${CSS.escape(id)}"]`)}
function showLevel(id){cur=id;document.querySelectorAll('.lv').forEach(x=>x.hidden=x.dataset.lv!==id);document.querySelectorAll('.crumb').forEach(c=>c.setAttribute('aria-pressed',c.dataset.lv===id));clear();document.getElementById('panel').innerHTML=`<p class="muted">${t.click}</p>`}
document.querySelectorAll('.crumb').forEach(c=>c.onclick=()=>showLevel(c.dataset.lv));
function clear(){document.querySelectorAll('.dim').forEach(x=>x.classList.remove('dim'));document.querySelectorAll('.on,.sel').forEach(x=>x.classList.remove('on','sel'))}
function decCards(ids){if(!ids.length)return`<p class="muted">${t.no_dec}</p>`;return ids.map(id=>{const d=D.decisions[id];if(!d)return'';return`<div class="dc"><p><code>${esc(id)}</code> <strong>${esc(d.title)}</strong> <span class="pill s-${esc(d.status)}">${esc(t['s_'+d.status]||d.status)}</span></p><p>${esc(d.decision)}</p><p><a href="#adr-${esc(id)}" class="declink" data-dec="${esc(id)}">${t.see_dec} →</a> · <a href="#" data-hlmap="${esc(id)}">${t.show_map}</a></p></div>`}).join('')}
function bindPanel(){document.querySelectorAll('#panel .declink').forEach(a=>a.onclick=e=>{e.preventDefault();goDec(a.dataset.dec)});document.querySelectorAll('#panel [data-hlmap]').forEach(a=>a.onclick=e=>{e.preventDefault();showOnMap(a.dataset.hlmap)});const o=document.querySelector('#panel [data-open]');if(o)o.onclick=()=>showLevel(o.dataset.open)}
function nodeInfo(id){const L=D.levels[cur],n=L.nodes[id];clear();const g=lvEl(cur).querySelector(`.node[data-id="${CSS.escape(id)}"]`);g&&g.classList.add('sel');
 const ins=L.edges.filter(e=>String(e.to)===id),outs=L.edges.filter(e=>String(e.from)===id);const ev=[].concat(n.evidence||[]).map(x=>`<code>${esc(x)}</code>`).join('<br>');
 const li=(arr,k)=>arr.map(e=>`<li>${esc((L.nodes[e[k]]||{}).label)}${e.label?' — '+esc(e.label):''}${e.tech?' <span class="muted">['+esc(e.tech)+']</span>':''}</li>`).join('');
 document.getElementById('panel').innerHTML=`<h3>${esc(n.label)}</h3><p class="muted">${esc(t.ty[n.type||'container']||n.type)}${n.tech?' · '+esc(n.tech):''}${n.owner?' · '+esc(n.owner):''}</p>${n.detail?`<p>${esc(n.detail)}</p>`:''}${n.drill?`<p><button class="btn" data-open="${esc(n.drill)}">⤵ ${t.open_level}: ${esc((D.levels[n.drill]||{}).name||n.drill)}</button></p>`:''}${ev?`<p><strong>${t.evidence}</strong><br>${ev}</p>`:''}<h4>${t.why}</h4>${decCards([].concat(n.decisions||[]))}${ins.length?`<h4>${t.in}</h4><ul>${li(ins,'from')}</ul>`:''}${outs.length?`<h4>${t.out}</h4><ul>${li(outs,'to')}</ul>`:''}`;bindPanel()}
function edgeInfo(i){const L=D.levels[cur],e=L.edges[i];clear();const g=lvEl(cur).querySelector(`.edge[data-i="${i}"]`);g&&g.classList.add('on');
 const ev=[].concat(e.evidence||[]).map(x=>`<code>${esc(x)}</code>`).join('<br>');
 document.getElementById('panel').innerHTML=`<h3>${esc((L.nodes[e.from]||{}).label)} → ${esc((L.nodes[e.to]||{}).label)}</h3><p class="muted">${esc(t['k_'+(e.kind||'sync')])}${e.tech?' · '+esc(e.tech):''}</p>${e.label?`<p>${esc(e.label)}</p>`:''}${ev?`<p><strong>${t.evidence}</strong><br>${ev}</p>`:''}<h4>${t.why}</h4>${decCards([].concat(e.decisions||[]))}`;bindPanel()}
document.querySelectorAll('.lv').forEach(lv=>{lv.querySelectorAll('.node').forEach(g=>{g.onclick=()=>nodeInfo(g.dataset.id);g.ondblclick=()=>{const n=D.levels[cur].nodes[g.dataset.id];if(n.drill)showLevel(n.drill)};g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();nodeInfo(g.dataset.id)}}});
 lv.querySelectorAll('.edge').forEach(g=>{g.onclick=()=>edgeInfo(+g.dataset.i);g.onkeydown=e=>{if(e.key==='Enter'){edgeInfo(+g.dataset.i)}}})});
function showOnMap(id){const w=D.where[id]||[];if(!w.length)return;sel('map');const lid=(w.find(x=>x[0]===cur)||w[0])[0];showLevel(lid);const el=lvEl(lid);el.querySelector('svg').classList.add('dim');
 w.filter(x=>x[0]===lid).forEach(([l,k,ref])=>{const g=k==='n'?el.querySelector(`.node[data-id="${CSS.escape(String(ref))}"]`):el.querySelector(`.edge[data-i="${ref}"]`);g&&g.classList.add('on')});
 const d=D.decisions[id];document.getElementById('panel').innerHTML=`<h3><code>${esc(id)}</code> ${esc(d.title)}</h3>${decCards([id])}`;bindPanel()}
function goDec(id){sel('decisions');const c=document.getElementById('adr-'+id);if(!c)return;c.hidden=false;c.scrollIntoView({behavior:'smooth',block:'start'});c.classList.add('flash');setTimeout(()=>c.classList.remove('flash'),1600)}
document.querySelectorAll('.declink').forEach(a=>a.onclick=e=>{e.preventDefault();goDec(a.dataset.dec)});
document.querySelectorAll('[data-showmap]').forEach(b=>b.onclick=()=>showOnMap(b.dataset.showmap));
document.querySelectorAll('[data-copyadr]').forEach(b=>b.onclick=async()=>{const txt=D.md[b.dataset.copyadr],old=b.textContent;try{await navigator.clipboard.writeText(txt)}catch(e){const a=document.createElement('textarea');a.value=txt;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove()}b.textContent=t.copied;setTimeout(()=>b.textContent=old,1400)});
let fstat='';const q=document.getElementById('q');
function filt(){const s=(q&&q.value||'').toLowerCase();document.querySelectorAll('.adr').forEach(c=>c.hidden=!((!fstat||c.dataset.status===fstat)&&(!s||c.dataset.text.includes(s))))}
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{fstat=b.dataset.filter;document.querySelectorAll('[data-filter]').forEach(x=>x.setAttribute('aria-pressed',x===b));filt()});if(q)q.oninput=filt;
const z=document.getElementById('zoom');z.onclick=()=>{const c=document.querySelector('.canvas');const f=c.classList.toggle('fit');z.textContent=f?t.zoom100:t.zoomfit};
document.getElementById('svgdl').onclick=()=>{const svg=lvEl(cur).querySelector('svg'),c=svg.cloneNode(true),cs=getComputedStyle(root);let css='';for(const s of document.styleSheets){try{for(const r of s.cssRules)if(/\.(n|e-|m-|lbl|sub|elb|edge|node|badge|drill|ln|hit|has-dec)/.test(r.selectorText||''))css+=r.cssText}catch(e){}}
 const vars=['--node','--nodebd','--person','--sys','--ext','--db','--sync','--async','--data','--fg','--mut','--card','--bd','--acc','--hl'].map(v=>v+':'+cs.getPropertyValue(v)).join(';');
 const st=document.createElementNS('http://www.w3.org/2000/svg','style');st.textContent=`svg{${vars};background:${cs.getPropertyValue('--card')}}`+css;c.insertBefore(st,c.firstChild);
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(c)],{type:'image/svg+xml'}));a.download=(D.title||'archbrief').toLowerCase().normalize('NFD').replace(/[^a-z0-9]+/g,'-')+'-'+cur+'.svg';document.body.appendChild(a);a.click();a.remove()};
const h=location.hash.slice(1);if(h.startsWith('adr-'))goDec(h.slice(4));else if(document.getElementById('t-'+h))sel(h);
})();
"""


# ---------------------------------------------------------------- export / template
def write_atomic(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".archbrief-", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def export_adr(m, out, force=False):
    t = T["en" if str(as_dict(m.get("meta")).get("lang", "")).lower().startswith("en") else "pt-BR"]
    out = Path(out)
    written, skipped, ds = [], [], []
    index = ["# Architecture Decision Records", "", f"| ID | {t['decision']} | {t['status']} |", "|---|---|---|"]
    for n, d in enumerate(decisions(m), 1):
        num = re.search(r"(\d+)$", str(d["id"]))
        fname = f"{int(num.group(1)) if num else n:04d}-{slug(d.get('title', d['id']))}.md"
        p = out / fname
        if p.exists() and not force and f"<!-- archbrief:{d['id']} -->" not in p.read_text(encoding="utf-8", errors="ignore"):
            skipped.append(fname)
            ds.append(diag("AB030", "warning", str(p), "Arquivo existente não foi gerado pelo ArchBrief; mantido",
                           fix="Use --force para sobrescrever, ou renomeie o arquivo"))
        else:
            write_atomic(p, adr_markdown(d, m, t))
            written.append(fname)
        st = d.get("status", "proposed")
        index.append(f"| [{d['id']}]({fname}) | {d.get('title', '')} | {t.get('s_' + st, st)} |")
    write_atomic(out / "README.md", "\n".join(index) + "\n")
    return {"written": written, "skipped": skipped, "dir": str(out)}, ds


TEMPLATE = {
    "schemaVersion": 1,
    "meta": {"title": "Nome do sistema", "subtitle": "Contexto em uma linha", "lang": "pt-BR", "mode": "design",
             "status": "rascunho", "owner": "Time", "date": "AAAA-MM-DD", "sources": ["docs/requisitos.md"]},
    "context": {"summary": "O que o sistema faz, para quem e a principal força que molda a arquitetura.",
                "goals": [], "non_goals": [], "constraints": [], "assumptions": [], "scale": ""},
    "quality": [{"id": "latencia", "name": "Latência", "target": "p95 < 300 ms", "priority": "alta"},
                {"id": "custo", "name": "Custo", "target": "", "priority": "média"}],
    "levels": [
        {"id": "contexto", "name": "Contexto", "kind": "context",
         "nodes": [{"id": "usuario", "label": "Usuário", "type": "person"},
                   {"id": "sistema", "label": "Sistema", "type": "system", "drill": "containers"},
                   {"id": "pagamento", "label": "Provedor de pagamento", "type": "external"}],
         "edges": [{"from": "usuario", "to": "sistema", "label": "usa"},
                   {"from": "sistema", "to": "pagamento", "label": "cobra", "tech": "HTTPS"}]},
        {"id": "containers", "name": "Containers", "kind": "container",
         "nodes": [{"id": "api", "label": "API", "type": "service", "tech": "Node.js", "decisions": ["ADR-001"]},
                   {"id": "banco", "label": "Banco", "type": "db", "tech": "PostgreSQL", "decisions": ["ADR-001"]}],
         "edges": [{"from": "api", "to": "banco", "label": "lê/grava", "kind": "data"}]}],
    "decisions": [{"id": "ADR-001", "title": "Banco relacional para pedidos", "status": "proposed", "source": "proposed",
                   "date": "AAAA-MM-DD", "context": "Por que a decisão é necessária.",
                   "options": [{"name": "PostgreSQL", "pros": ["transações"], "cons": ["escala vertical"], "chosen": True},
                               {"name": "DynamoDB", "pros": ["escala"], "cons": ["consultas ad hoc"]}],
                   "decision": "Usar PostgreSQL.", "rationale": "Por que esta opção venceu.",
                   "consequences": {"positive": [""], "negative": [""]},
                   "quality": {"latencia": "+", "custo": "0"}, "review_trigger": "Quando rever."}],
    "risks": [],
}


def main(argv):
    ap = argparse.ArgumentParser(prog="archbrief", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("template")
    p.add_argument("--lang", default="pt-BR")
    p.add_argument("--json", action="store_true", help="(saída já é JSON)")
    for name in ("validate", "render", "export-adr"):
        p = sp.add_parser(name)
        p.add_argument("model")
        p.add_argument("--json", action="store_true")
        p.add_argument("--repo-root")
        if name == "render":
            p.add_argument("-o", "--out", required=True)
        if name == "export-adr":
            p.add_argument("--out", required=True)
            p.add_argument("--force", action="store_true")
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
    try:
        m = json.loads(Path(a.model).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as ex:
        out = envelope("archbrief", [diag("AB000", "error", a.model, "Modelo ilegível", str(ex)[:200])])
        print(json.dumps(out, ensure_ascii=False, indent=2) if a.json else out["diagnostics"][0]["message"] + f": {ex}")
        return 2
    ds = validate(m, a.repo_root)
    errs = [d for d in ds if d["severity"] == "error"]
    if a.cmd == "validate":
        res = {"levels": len(levels(m)), "decisions": len(decisions(m)),
               "hypotheses": sum(1 for d in decisions(m) if d.get("status") == "hypothesis")}
        if a.json:
            print(json.dumps(envelope("archbrief", ds, res), ensure_ascii=False, indent=2))
        else:
            for d in ds:
                print(f"[{d['severity'][:4].upper()}] {d['code']} {d['subject']}: {d['message']}"
                      + (f" ({d['evidence']})" if d.get("evidence") else "") + (f"\n        → {d['fix']}" if d.get("fix") else ""))
            print(("OK" if not errs else "FALHOU") + f" — {len(errs)} erro(s), {len(ds) - len(errs)} aviso(s)/info")
        return 1 if errs else 0
    if errs:
        out = envelope("archbrief", ds, {"written": False})
        print(json.dumps(out, ensure_ascii=False, indent=2) if a.json else
              "Modelo com erros; nada foi escrito. Rode 'validate' para os detalhes.\n" +
              "\n".join(f"  {d['code']} {d['subject']}: {d['message']}" for d in errs))
        return 1
    if a.cmd == "export-adr":
        res, extra = export_adr(m, a.out, a.force)
        out = envelope("archbrief", ds + extra, res)
        print(json.dumps(out, ensure_ascii=False, indent=2) if a.json else
              f"{len(res['written'])} ADR(s) em {res['dir']}" + (f"; mantidos: {', '.join(res['skipped'])}" if res["skipped"] else ""))
        return 0
    page = render(m, ds)
    write_atomic(a.out, page)
    res = {"written": True, "out": str(a.out), "bytes": len(page.encode()), "levels": len(levels(m)), "decisions": len(decisions(m))}
    print(json.dumps(envelope("archbrief", ds, res), ensure_ascii=False, indent=2) if a.json else
          f"Gerado {a.out} ({res['bytes']} bytes) — {res['levels']} nível(is), {res['decisions']} decisão(ões), {len(ds)} aviso(s)/info")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
