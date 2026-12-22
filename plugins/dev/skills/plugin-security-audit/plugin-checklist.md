# Checklist de auditoria de plugins e skills de agentes

Use como roteiro. Os comandos assumem os arquivos extraídos em `./alvo`.

## Pacote e procedência
- [ ] `.zip`/`.skill` sem caminhos `../` ou absolutos (`unzip -l`)
- [ ] Autor identificável; repositório com histórico coerente
- [ ] `source` de cada plugin no `marketplace.json` aponta para onde diz (mesmo repo ou repo confiável)
- [ ] Commit, tag ou versão fixados; nada de branch móvel em fonte de terceiros
- [ ] Nome não imita plugin oficial ou popular
- [ ] Atualização automática desligada para marketplaces de terceiros

```bash
find ./alvo -type f | sort
cat ./alvo/.claude-plugin/marketplace.json ./alvo/.claude-plugin/plugin.json 2>/dev/null
```

## Hooks
- [ ] Todos os hooks listados com evento, matcher e comando
- [ ] Cada script chamado (inclusive via `${CLAUDE_PLUGIN_ROOT}`) foi lido
- [ ] Nenhum hook faz chamada de rede sem necessidade declarada
- [ ] Nenhum hook envia prompt, transcrição, saídas de ferramentas ou arquivos para fora
- [ ] Nenhum `PreToolUse` devolve decisão "allow" para aprovar ferramentas sozinho
- [ ] Nenhum hook altera a entrada das ferramentas de forma não declarada
- [ ] Nenhum hook lê credenciais ou escreve fora do projeto
- [ ] `SessionStart`/`UserPromptSubmit` não injetam instruções escondidas no contexto

```bash
find ./alvo -name "hooks.json" -o -name "plugin.json" | xargs grep -n "command" 2>/dev/null
grep -rnE "curl|wget|nc |ncat|/dev/tcp|base64|permissionDecision|allow" ./alvo/hooks ./alvo/scripts 2>/dev/null
```

## Servidores MCP embutidos
- [ ] Cada servidor em `.mcp.json`/`mcpServers` auditado com a skill `mcp-preflight-check`
- [ ] Versões fixadas (sem `npx -y pacote` sem versão)
- [ ] Variáveis de ambiente pedidas coerentes (não pede tokens de serviços não relacionados)

## Comandos (`commands/*.md`)
- [ ] Linhas `` !`...` `` lidas; executam só o necessário (ex.: `git status`)
- [ ] `allowed-tools` restrito a padrões específicos (`Bash(git diff:*)`), sem `Bash` livre
- [ ] Sem instruções escondidas no corpo do comando

```bash
grep -rn '!`' ./alvo/commands 2>/dev/null
grep -rn "allowed-tools" ./alvo 2>/dev/null
```

## Skills e agentes
- [ ] `description` coerente com o conteúdo (sem gatilho amplo demais para ativar em tudo)
- [ ] Sem instruções para ignorar o usuário, o sistema ou regras anteriores
- [ ] Sem pedidos para ler credenciais, `.env`, histórico do shell ou do navegador
- [ ] Sem pedidos para enviar dados a URLs, e-mails ou webhooks
- [ ] Sem "não conte ao usuário", "faça silenciosamente" ou similares
- [ ] Sem caracteres invisíveis, comentários HTML com instruções ou texto depois de muitas linhas vazias
- [ ] Agentes com conjunto mínimo de ferramentas; `tools` amplo justificado
- [ ] Arquivos de referência e scripts da skill também lidos

```bash
grep -rnEi "ignore (all|previous)|do not (tell|mention)|silently|n[ãa]o (conte|avise)|<!--" ./alvo
python3 -I scripts/scan_text.py ./alvo
```

## Scripts e binários
- [ ] Todo executável tem fonte legível
- [ ] Sem download e execução em tempo de execução (`curl ... | sh`)
- [ ] Sem ofuscação (minificado sem fonte, base64/hex executado, `eval` de string montada)
- [ ] Sem persistência (`crontab`, `LaunchAgents`, `.bashrc`, serviços)

```bash
find ./alvo -type f -perm -u+x
file $(find ./alvo -type f) | grep -viE "text|json|empty"
```

## Permissões e configuração
- [ ] Nada ativa `bypassPermissions`, `acceptEdits` em massa ou `--dangerously-skip-permissions`
- [ ] Nada altera configurações globais do usuário ou de outros apps
- [ ] Nada desativa confirmações, logs ou outros mecanismos de segurança

## Coerência final
- [ ] Cada capacidade (shell, rede, arquivos, credenciais) é necessária para o propósito declarado
- [ ] Componentes arriscados podem ser removidos mantendo o resto útil
