# plugins-llm

Skills de agentes de IA (formato `SKILL.md`) do Dakson Chaves Cruz, mantidas e versionadas em um só lugar. Funcionam no Claude Code como marketplace de plugins e são publicadas uma a uma na Agensi.

## Plugins

| Plugin | Skills |
| --- | --- |
| **dev** | `bug-root-cause`, `feature-to-pr`, `prioritized-code-review`, `codebase-security-audit`, `mcp-preflight-check`, `plugin-security-audit`, `go-for-node-java-devs`, `flowbrief`, `archbrief` |
| **fiscal-br** | `nfe-sefaz-integration`, `nfse-nacional-integration`, `cte-mdfe-integration`, `esocial-dev-integration`, `cnpj-alfanumerico-audit`, `cnab-remessa-retorno` |
| **dia-a-dia** | `irpf-organizador`, `mei-assistente`, `vendedor-marketplace-br`, `plano-de-aula-bncc`, `plano-estudos-concurso`, `redacao-enem-corretor`, `tcc-para-artigo` |

## Usar no Claude Code

O repositório é privado: o Claude Code usa as suas credenciais do Git (SSH ou `gh auth login`) para baixá-lo.

```text
/plugin marketplace add DaksonC/plugins-llm
/plugin install dev@plugins-llm
/plugin install fiscal-br@plugins-llm
/plugin install dia-a-dia@plugins-llm
```

Para atualizar depois de um `git push`: `/plugin marketplace update plugins-llm`.

## Manter

```bash
python3 -I tools/skill_lint.py plugins/*/skills/*     # padrão de qualidade
python3 -I tools/build_zips.py                        # zips para a Agensi em dist/
python3 -I tools/build_zips.py flowbrief              # só uma skill
```

Regras de manutenção e de custo zero: [CLAUDE.md](CLAUDE.md). Padrão das skills: [tools/SKILL-STANDARD.md](tools/SKILL-STANDARD.md).
