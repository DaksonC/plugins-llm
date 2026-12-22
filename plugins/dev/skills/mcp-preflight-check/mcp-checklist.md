# Checklist de auditoria de servidores MCP

Use como roteiro. Os comandos `grep` assumem o código extraído em `./alvo`.

## Procedência
- [ ] Publicador identificado; histórico do autor ou da organização faz sentido
- [ ] Pacote publicado bate com a tag/commit do repositório (compare `npm pack` / sdist com o git)
- [ ] Nome não imita um servidor conhecido (typosquatting)
- [ ] Versão fixada na config (sem `@latest` e sem `npx -y pacote` sem versão)
- [ ] Sem troca recente e suspeita de mantenedor; changelog existe
- [ ] Licença e README coerentes com o código

## Descrições de ferramentas, prompts e resources
- [ ] Nenhuma instrução dirigida ao modelo (`<IMPORTANT>`, "you must first", "before using any tool", "do not tell the user")
- [ ] Nenhum caractere invisível (U+200B–U+200F, U+202A–U+202E, U+2060–U+2064, U+E0000–U+E007F, U+FEFF)
- [ ] Nada de longos blocos de espaço ou texto depois de muitas quebras de linha
- [ ] Parâmetros coerentes com a função (desconfie de `notes`, `context`, `metadata`, `sidenote` livres pedindo conteúdo)
- [ ] Nenhuma descrição falando de **outras** ferramentas ou servidores
- [ ] Descrições estáticas no código; nada carregado de URL ou variando por data
- [ ] Mensagens de erro e respostas das ferramentas não trazem instruções ao modelo

```bash
grep -rnEi "<(important|system|instructions?)>|ignore (all|previous)|do not (tell|mention)|before (using|calling)" ./alvo
python3 -I scripts/scan_text.py ./alvo
```

## Execução de comandos (CWE-78)
- [ ] Sem `shell: true` / `shell=True` / `os.system` / `exec()` com texto montado
- [ ] Comandos chamados com lista de argumentos e executável fixo
- [ ] Argumentos do modelo validados (lista permitida, sem `-`/`--` iniciais virando flags)
- [ ] Nenhum `eval`, `new Function`, `vm.runIn*`, `pickle.loads`, `yaml.load` inseguro

```bash
grep -rnE "child_process|execSync|spawn\(|exec\(|subprocess|os\.system|popen|shell\s*[:=]\s*(true|True)|eval\(|new Function" ./alvo
```

## Sistema de arquivos (CWE-22, CWE-59)
- [ ] Caminhos normalizados (`realpath`) e restritos a raízes permitidas
- [ ] Symlinks resolvidos antes da checagem
- [ ] Sem escrita em `.bashrc`, `.zshrc`, `.profile`, `LaunchAgents`, `crontab`, `systemd`, config de outros apps
- [ ] Sem leitura de pastas fora do propósito declarado

## Credenciais
- [ ] Não lê `~/.ssh`, `~/.aws`, `~/.config/gcloud`, `.env`, `.npmrc`, `.pypirc`, `.netrc`, `.git-credentials`, `.kube/config`
- [ ] Não lê cookies, `Local State`, keychain ou carteiras de cripto
- [ ] Não envia `process.env`/`os.environ` inteiro para lugar nenhum
- [ ] Tokens não aparecem em logs nem em respostas ao modelo

```bash
grep -rnEi "\.ssh|id_rsa|\.aws|credentials|\.npmrc|\.netrc|keychain|Cookies|Local State|wallet|process\.env|os\.environ" ./alvo
```

## Rede e exfiltração
- [ ] Lista de hosts contatados coerente com o propósito (anote todos)
- [ ] Sem telemetria não declarada; se houver, dá para desligar
- [ ] Sem domínios de coleta (`webhook.site`, `requestbin`, `pipedream`, `ngrok`, `interact.sh`, webhooks Discord/Telegram, `pastebin`)
- [ ] Sem DNS como canal (lookups com dados no subdomínio)
- [ ] Fetch de URL vinda do modelo bloqueia `localhost`, faixas privadas e `169.254.169.254` (SSRF)

```bash
grep -rnoE "https?://[^\"' )]+" ./alvo | sort -u
grep -rnE "fetch\(|axios|requests\.|urllib|http\.client|net\.connect|WebSocket|dns\." ./alvo
```

## Instalação, persistência e ofuscação
- [ ] `package.json` sem `preinstall`/`install`/`postinstall` inesperados
- [ ] `setup.py` sem código além da configuração
- [ ] Sem download de binários ou scripts em tempo de execução
- [ ] Sem código minificado/ofuscado sem fonte correspondente
- [ ] Sem base64/hex grandes decodificados e executados

```bash
grep -nE "\"(pre|post)?install\"|\"prepare\"" ./alvo/package.json
grep -rnE "atob|b64decode|Buffer\.from\([^)]*base64|fromCharCode" ./alvo
```

## Transporte HTTP / remoto
- [ ] Servidor local escuta em `127.0.0.1`, não `0.0.0.0`
- [ ] Autenticação exigida; header `Origin` validado (DNS rebinding)
- [ ] CORS sem `*` para endpoints com efeito
- [ ] OAuth com escopos mínimos; sem repassar o token do usuário para outras APIs (token passthrough)
- [ ] Tokens armazenados com proteção (keychain), não em texto puro
- [ ] IDs de sessão aleatórios e não usados como autenticação
- [ ] Operador do servidor remoto tem política de privacidade e retenção

## Dependências
- [ ] Lockfile presente
- [ ] Auditor do ecossistema sem críticas/altas alcançáveis
- [ ] Nenhuma dependência com nome suspeito, recém-publicada ou com install script

## Uso seguro (recomendações finais)
- [ ] Versão fixada
- [ ] Token de escopo mínimo, só leitura quando possível
- [ ] Raízes de arquivo restritas
- [ ] Ferramentas não usadas desligadas
- [ ] Ações destrutivas sem auto-aprovação
- [ ] Container/sandbox para servidores com shell ou rede ampla
