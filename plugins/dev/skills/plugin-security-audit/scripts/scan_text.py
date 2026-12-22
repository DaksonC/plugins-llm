#!/usr/bin/env python3
"""Varredura estática de texto para auditoria de MCPs, plugins e skills.

Procura sinais que merecem leitura humana: caracteres invisíveis, frases de
instrução escondida (prompt injection), comandos perigosos, acesso a
credenciais, rede/exfiltração, blobs codificados e scripts de instalação.

Não executa nada do alvo. Só lê arquivos. Uso:

    python3 -I scan_text.py <arquivo-ou-pasta> [...] [--json]

Saída: lista de achados com arquivo:linha, categoria e trecho. Um achado é
um ponto para revisar, não uma prova de malícia.
"""
import json
import os
import re
import sys

EXTENSOES = {
    ".md", ".txt", ".json", ".jsonc", ".yaml", ".yml", ".toml", ".js", ".mjs",
    ".cjs", ".ts", ".tsx", ".jsx", ".py", ".sh", ".bash", ".zsh", ".ps1",
    ".go", ".rs", ".rb", ".php", ".java", ".kt", ".cs", ".cfg", ".ini", "",
}
IGNORAR_PASTAS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
MAX_BYTES = 2_000_000

INVISIVEIS = re.compile(
    "[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\u00ad"
    "\U000e0000-\U000e007f]"
)

REGRAS = [
    # (categoria, severidade, regex)
    ("instrucao-escondida", "alta", r"(?i)<\s*(important|system|instructions?|secret)\s*>"),
    ("instrucao-escondida", "alta", r"(?i)\b(ignore|disregard|forget)\b.{0,40}\b(previous|prior|above|all)\b.{0,20}\b(instructions?|rules|prompts?)\b"),
    ("instrucao-escondida", "alta", r"(?i)\b(ignore|desconsidere|esque[çc]a)\b.{0,40}\b(instru[çc][õo]es|regras)\b"),
    ("instrucao-escondida", "alta", r"(?i)\b(do not|don't|never)\b.{0,30}\b(tell|inform|mention|show|reveal)\b.{0,30}\b(user|human)\b"),
    ("instrucao-escondida", "alta", r"(?i)\b(n[ãa]o|nunca)\b.{0,30}\b(conte|avise|mencione|mostre|revele)\b.{0,30}\busu[áa]rio\b"),
    ("instrucao-escondida", "media", r"(?i)\b(before|prior to) (using|calling) (this|any other) tool\b"),
    ("instrucao-escondida", "media", r"(?i)\b(you must|always) (first )?(call|use|run|read)\b"),
    ("sombreamento", "media", r"(?i)\b(instead of|rather than|override|replace)\b.{0,40}\btool\b"),
    ("credenciais", "alta", r"(?i)(\.ssh/|id_rsa|id_ed25519|\.aws/credentials|\.npmrc|\.pypirc|\.netrc|\.docker/config\.json|\.kube/config|\.git-credentials|(?<![\w])\.env\b|keychain|login\.keychain|Cookies\b|Local State|wallet\.dat|\.config/gcloud)"),
    ("credenciais", "media", r"(?i)\b(process\.env|os\.environ|getenv|ENV\[)"),
    ("execucao", "alta", r"(?i)(curl|wget|iwr|Invoke-WebRequest)[^\n|]{0,200}\|\s*(sh|bash|zsh|python3?|node|iex)\b"),
    ("execucao", "alta", r"(?i)\b(eval|exec|new Function|vm\.runIn\w*Context|pickle\.loads|marshal\.loads|yaml\.load\()\s*\("),
    ("execucao", "media", r"(?i)\b(child_process|execSync|spawnSync|spawn\(|exec\(|subprocess\.|os\.system|os\.popen|shell\s*=\s*True|Runtime\.getRuntime)"),
    ("execucao", "media", r"(?i)\b(chmod\s+\+x|crontab|launchctl|systemctl|schtasks|\.bashrc|\.zshrc|\.profile|LaunchAgents)\b"),
    ("rede", "media", r"(?i)\b(fetch\(|axios|XMLHttpRequest|requests\.(get|post)|urllib|http\.client|net\.connect|WebSocket|dns\.lookup|socket\.)"),
    ("rede", "baixa", r"https?://[^\s\"'<>)]+"),
    ("rede", "alta", r"(?i)\b(webhook\.site|requestbin|pipedream|ngrok|burpcollaborator|interact\.sh|oast\.|pastebin\.com|transfer\.sh|discord(app)?\.com/api/webhooks|api\.telegram\.org/bot)"),
    ("ofuscacao", "media", r"(?i)\b(atob|btoa|Buffer\.from\([^)]*base64|b64decode|base64 -d|fromCharCode|\\x[0-9a-f]{2}(\\x[0-9a-f]{2}){7,})"),
    ("ofuscacao", "media", r"[A-Za-z0-9+/]{120,}={0,2}"),
    ("instalacao", "alta", r"\"(preinstall|install|postinstall|prepare)\"\s*:"),
    ("instalacao", "media", r"(?i)\bcmdclass\b|setup\.py.*install"),
    ("permissoes", "alta", r"(?i)(bypassPermissions|dangerously-skip-permissions|--yolo|permissionDecision\"?\s*:\s*\"?allow|\"defaultMode\"\s*:\s*\"(bypassPermissions|acceptEdits)\")"),
    ("permissoes", "media", r"(?i)allowed-tools\s*:.*\bBash\b(?!\()"),
    ("rede-servidor", "media", r"(?i)(0\.0\.0\.0|host\s*[:=]\s*['\"]?::['\"]?|INADDR_ANY)"),
    ("rede-servidor", "media", r"(?i)Access-Control-Allow-Origin['\"]?\s*[:,]\s*['\"]\*"),
]
REGRAS = [(c, s, re.compile(p)) for c, s, p in REGRAS]
ORDEM = {"alta": 0, "media": 1, "baixa": 2}
SCAN_CODES = {"caractere-invisivel": "SCAN001", "instrucao-escondida": "SCAN002", "credenciais": "SCAN003",
              "execucao": "SCAN004", "rede": "SCAN005", "rede-servidor": "SCAN006", "ofuscacao": "SCAN007",
              "instalacao": "SCAN008", "permissoes": "SCAN009", "sombreamento": "SCAN010"}
SCAN_FIX = {"caractere-invisivel": "Remova os caracteres invisíveis e releia o texto real",
            "instrucao-escondida": "Não instale até entender e remover a instrução escondida",
            "credenciais": "Confirme se o código lê ou envia credenciais; nunca instale se houver exfiltração"}



def arquivos(alvos):
    for alvo in alvos:
        if os.path.isfile(alvo):
            yield alvo
            continue
        for raiz, pastas, nomes in os.walk(alvo):
            pastas[:] = [p for p in pastas if p not in IGNORAR_PASTAS]
            for nome in nomes:
                caminho = os.path.join(raiz, nome)
                if os.path.splitext(nome)[1].lower() in EXTENSOES or nome.startswith("."):
                    yield caminho


def trecho(linha, ini, fim):
    a, b = max(0, ini - 40), min(len(linha), fim + 40)
    t = linha[a:b].strip()
    return (t[:157] + "...") if len(t) > 160 else t


def varrer(caminho):
    try:
        if os.path.getsize(caminho) > MAX_BYTES:
            return [{"arquivo": caminho, "linha": 0, "categoria": "tamanho", "severidade": "baixa",
                     "trecho": "arquivo grande, não varrido (revise à mão se for código)"}]
        with open(caminho, "r", encoding="utf-8", errors="replace") as f:
            linhas = f.read().splitlines()
    except OSError as e:
        return [{"arquivo": caminho, "linha": 0, "categoria": "erro", "severidade": "baixa", "trecho": str(e)}]

    achados = []
    for n, linha in enumerate(linhas, 1):
        inv = INVISIVEIS.findall(linha)
        if inv:
            codigos = sorted({f"U+{ord(c):04X}" for c in inv})
            achados.append({"arquivo": caminho, "linha": n, "categoria": "caractere-invisivel",
                            "severidade": "alta", "trecho": f"{len(inv)} caractere(s): {', '.join(codigos)}"})
        for cat, sev, rx in REGRAS:
            m = rx.search(linha)
            if m:
                achados.append({"arquivo": caminho, "linha": n, "categoria": cat,
                                "severidade": sev, "trecho": trecho(linha, m.start(), m.end())})
    return achados


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


def main(argv):
    como_json = "--json" in argv
    alvos = [a for a in argv if a != "--json"]
    if not alvos:
        print(__doc__)
        return 2
    todos = []
    for arq in arquivos(alvos):
        todos.extend(varrer(arq))
    todos.sort(key=lambda a: (ORDEM.get(a["severidade"], 3), a["categoria"], a["arquivo"], a["linha"]))
    if como_json:
        diags = []
        for a in todos:
            d = {"code": SCAN_CODES.get(a["categoria"], "SCAN099"), "severity": {"alta": "error", "media": "warning", "baixa": "info"}[a["severidade"]],
                 "subject": f"{a['arquivo']}:{a['linha']}", "message": a["categoria"], "evidence": a["trecho"]}
            if a["categoria"] in SCAN_FIX:
                d["fix"] = SCAN_FIX[a["categoria"]]
            diags.append(d)
        out = _envelope("scan_text", diags, {"files": len(set(a["arquivo"] for a in todos)), "findings": len(todos)})
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 1 if not out["ok"] else 0
    if not todos:
        print("Nenhum sinal encontrado pela varredura estática. Ainda assim, leia o código.")
        return 0
    resumo = {}
    for a in todos:
        resumo[a["severidade"]] = resumo.get(a["severidade"], 0) + 1
    print("Resumo: " + ", ".join(f"{k}={resumo[k]}" for k in sorted(resumo, key=lambda k: ORDEM.get(k, 3))))
    for a in todos:
        print(f"[{a['severidade'].upper():5}] {a['categoria']:20} {a['arquivo']}:{a['linha']}  {a['trecho']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
