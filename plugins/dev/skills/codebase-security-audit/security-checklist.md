# Checklist de segurança

Baseado no OWASP Top 10 e no OWASP ASVS. Use como roteiro; marque só o que se aplica à stack.

## Segredos
- [ ] Nenhuma chave, token ou senha no código ou em arquivos versionados
- [ ] `.env` e similares no `.gitignore`; existe um `.env.example` sem valores reais
- [ ] Histórico do git sem segredos (`git log -p -S 'API_KEY'`, ou ferramentas como gitleaks/trufflehog)
- [ ] Segredos não aparecem em logs, mensagens de erro nem no bundle do front-end
- [ ] Variáveis públicas do front (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`) não contêm segredos

## Entrada e injeção (CWE-20, 78, 79, 89, 22, 502)
- [ ] Consultas SQL/NoSQL parametrizadas ou via ORM, sem concatenar string
- [ ] Nenhum `exec`/`system`/`child_process`/`subprocess(shell=True)` com entrada do usuário
- [ ] Caminhos de arquivo normalizados e restritos a um diretório base
- [ ] Sem `eval`, `new Function`, `pickle.loads`, `yaml.load` inseguro, deserialização de dado não confiável
- [ ] Validação de entrada por schema (zod, pydantic, joi, class-validator...) nas bordas
- [ ] Regex sem risco de ReDoS em entrada do usuário

## Autenticação (CWE-287, 307, 521, 798)
- [ ] Senhas com argon2id ou bcrypt (nunca MD5/SHA puro)
- [ ] Rate limit e/ou bloqueio após tentativas no login, reset e OTP
- [ ] JWT: assinatura verificada, algoritmo fixo, `exp` checado, segredo forte
- [ ] Sessão invalidada no logout e na troca de senha; tempo de expiração definido
- [ ] Tokens de reset/convite aleatórios, de uso único e com validade curta
- [ ] MFA disponível para contas administrativas

## Autorização (CWE-284, 639, 862, 863)
- [ ] Toda rota/ação sensível checa permissão no servidor
- [ ] Recursos buscados com filtro do dono (`where user_id = current_user`) e não só pelo id
- [ ] Multi-tenant: toda consulta filtra pelo tenant
- [ ] Campos como `role`, `isAdmin`, `owner_id` não são aceitos do cliente (mass assignment)
- [ ] Ações administrativas exigem papel explícito

## Dados sensíveis e LGPD (CWE-200, 312, 532)
- [ ] Respostas da API retornam só os campos necessários (sem hash de senha, tokens, dados internos)
- [ ] Logs sem senhas, tokens, documentos, cartões ou dados de saúde
- [ ] HTTPS obrigatório; HSTS em produção
- [ ] Dados sensíveis criptografados em repouso quando exigido
- [ ] Erros em produção sem stack trace nem detalhes internos
- [ ] Existe forma de exportar e apagar os dados de um usuário

## Web (CWE-352, 601, 918, 942, 1021)
- [ ] Saída escapada; uso de `innerHTML`/`dangerouslySetInnerHTML`/`v-html` só com conteúdo sanitizado
- [ ] Proteção CSRF em formulários/rotas com cookie de sessão
- [ ] CORS com lista de origens explícita; nunca `*` junto com credenciais
- [ ] Cookies de sessão com `HttpOnly`, `Secure` e `SameSite`
- [ ] Fetch de URLs fornecidas pelo usuário bloqueia IPs internos e metadata de nuvem (SSRF)
- [ ] Redirecionamentos só para destinos da lista permitida
- [ ] Headers: `Content-Security-Policy`, `X-Content-Type-Options`, `frame-ancestors`/`X-Frame-Options`, `Referrer-Policy`

## Upload de arquivos (CWE-434)
- [ ] Tipo validado pelo conteúdo (magic bytes), não só pela extensão
- [ ] Limite de tamanho no servidor
- [ ] Nome gerado pelo servidor; arquivo fora da pasta pública ou em bucket com URL assinada
- [ ] Imagens reprocessadas; SVG e HTML tratados como perigosos

## Dependências (CWE-1104)
- [ ] Lockfile versionado
- [ ] Auditor do ecossistema sem vulnerabilidades críticas/altas alcançáveis
- [ ] Dependabot/Renovate ou rotina de atualização configurada
- [ ] Sem pacotes abandonados ou com nome suspeito (typosquatting)

## Configuração e infraestrutura
- [ ] Debug e endpoints de diagnóstico desligados em produção
- [ ] Containers não rodam como root; imagem base mínima e atualizada
- [ ] Buckets e bancos sem acesso público indevido
- [ ] Permissões de IAM/CI no mínimo necessário
- [ ] Workflows do GitHub Actions sem `pull_request_target` inseguro e sem segredos expostos em logs
- [ ] Backups existem e foram testados

## Aplicações com IA/LLM
- [ ] Conteúdo externo (páginas, e-mails, arquivos) tratado como dado, nunca como instrução
- [ ] Saída do modelo validada antes de virar SQL, shell, código ou chamada de ferramenta
- [ ] Chaves de API só no servidor
- [ ] Limite de custo/uso por usuário
