# FlowBrief model reference (schemaVersion 1)

```jsonc
{
  "schemaVersion": 1,
  "meta": {
    "title": "Checkout with Pix",          // required
    "subtitle": "one-line context",
    "lang": "pt-BR",                       // pt-BR | en  (page language)
    "status": "draft",                     // free text: draft, proposal, approved, in production
    "owner": "Payments squad",
    "date": "2026-12-22",
    "direction": "auto",                   // auto | LR | TB  (auto = vertical when > 5 layers)
    "sources": ["docs/rfc.md", "src/payments/"]
  },
  "business": {
    "summary": "2-3 sentences: what, why it matters, what decision is expected.",
    "problem": "current pain, with numbers only if the user gave them",
    "impact": ["expected outcome", "..."],
    "decisions": [{"decision": "", "owner": "", "due": "", "status": "open"}],
    "risks": [{"risk": "", "probability": "low|medium|high", "impact": "low|medium|high",
               "mitigation": "", "owner": ""}],     // pt-BR also: baixa/média/alta, baixo/médio/alto
    "metrics": [{"name": "", "current": "", "target": ""}],
    "timeline": [{"phase": "", "when": "", "status": ""}],
    "costs": [{"item": "", "value": ""}],
    "open_questions": [""]
  },
  "nodes": [
    {"id": "api", "label": "Payments API", "type": "service",
     "sublabel": "short role (≤ 48 chars)", "owner": "team", "detail": "longer explanation",
     "evidence": ["src/payments/pix.controller.ts:18-64"]}
  ],
  "edges": [
    {"from": "api", "to": "psp", "label": "create charge", "kind": "main",
     "condition": "when/why this path happens", "evidence": "src/x.ts:40"}
  ],
  "qa": {
    "extra_scenarios": [{"title": "", "given": "", "steps": [""], "then": ""}],
    "test_data": [""],
    "out_of_scope": [""]
  },
  "tech": {
    "notes": [""],
    "nfr": [{"name": "p95 latency", "target": "< 300 ms"}]
  }
}
```

## Node types

| type | Use for | Shape |
| --- | --- | --- |
| `start` | where the flow begins (user action, trigger, cron) | pill |
| `end` | final outcomes — success **and** failure endings | pill |
| `actor` | person or role acting | rounded with person icon |
| `ui` | screen, app, page | box with title bar |
| `service` | API, function, backend component | box |
| `db` | database, storage | cylinder |
| `queue` | queue, topic, webhook, event bus | box with bars |
| `external` | third party (PSP, SEFAZ, bank, SaaS) | dashed box |
| `step` | generic step / activity | box |
| `decision` | yes/no or multi-way choice (needs ≥ 2 exits with conditions) | diamond |

## Edge kinds

| kind | Meaning | Style |
| --- | --- | --- |
| `main` | expected path | solid blue |
| `alt` | valid alternative (expired, cancelled by user, retry) | solid amber |
| `failure` | error, timeout, rejection | dashed red |
| `async` | event/callback/webhook, not request-response | dotted gray |

## Writing good models

- **Labels**: verb + object for steps ("Validate CPF"), question for decisions ("Paid?"), noun for components ("Payments API"). ≤ 40 chars; push the rest to `sublabel`/`detail`.
- **Conditions** on every decision exit and every failure: they become the QA scenario names and Gherkin steps.
- **Ends**: give each outcome its own `end` node ("Order confirmed", "QR expired", "Charge error") — QA scenarios end there.
- **Loops**: retries and returns are fine; each loop gets its own scenario.
- **Ids**: short, stable, kebab or snake case; they appear in the technical tab.
- **Split** when there are > 25 nodes: one page for the overview, one per sub-flow.
