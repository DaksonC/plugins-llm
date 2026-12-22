# Regras deste repositório

Repositório **privado** com as skills de agentes de IA do Dakson, organizadas como marketplace de plugins do Claude Code.

## Custo zero no GitHub (obrigatório)

- **Não criar GitHub Actions** (`.github/workflows/`): em repositório privado elas consomem minutos pagos depois da franquia. Validação roda localmente (`tools/`).
- **Não usar Git LFS**, GitHub Packages, Releases com binários nem Codespaces.
- **Não versionar arquivos gerados**: `.zip`, `dist/`, caches. O `.gitignore` já cobre; gere os zips localmente com `tools/build_zips.py`.
- Imagens só se forem pequenas (logos PNG de 512×512 até ~50 KB).

## Estrutura

```
.claude-plugin/marketplace.json     # catálogo: dev, fiscal-br, dia-a-dia
plugins/<plugin>/.claude-plugin/plugin.json
plugins/<plugin>/skills/<skill>/SKILL.md (+ CHANGELOG.md, referências, scripts/)
tools/SKILL-STANDARD.md             # padrão de qualidade
tools/skill_lint.py                 # verificador do padrão
tools/build_zips.py                 # zips para a Agensi (em dist/)
tools/nova-skill/                   # modelo para skills novas
```

## Ao criar ou alterar uma skill

1. Siga `tools/SKILL-STANDARD.md` (skill nova: copie `tools/nova-skill/`).
2. Incremente `metadata.version` (semver) e adicione a entrada no `CHANGELOG.md` da skill.
3. Se mudou o conjunto de skills de um plugin, incremente `version` no `plugin.json` dele.
4. Rode `python3 -I tools/skill_lint.py plugins/*/skills/*` até zero erros.
5. Teste os scripts alterados com um caso válido e um inválido (texto e `--json`).
6. Commits pequenos, mensagem em português descrevendo o porquê.
