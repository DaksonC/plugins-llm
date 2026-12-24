# ArchBrief model reference (schemaVersion 1)

```jsonc
{
  "schemaVersion": 1,
  "meta": {
    "title": "Payments platform — architecture",   // required
    "subtitle": "one-line context",
    "lang": "pt-BR",          // pt-BR | en
    "mode": "design",         // design | reverse
    "status": "draft",        // free text
    "owner": "Platform team", "date": "2026-12-24",
    "direction": "auto",      // auto | LR | TB (auto = vertical when > 4 layers)
    "sources": ["docs/requirements.md", "src/"]
  },
  "context": {
    "summary": "What the system does, for whom, and the main force shaping it.",
    "goals": [], "non_goals": [], "constraints": [], "assumptions": [],
    "scale": "only numbers the user gave"
  },
  "quality": [
    {"id": "latency", "name": "Latency", "target": "p95 < 300 ms", "priority": "high"}   // alta|média|baixa or high|medium|low
  ],
  "levels": [
    {"id": "context", "name": "Context", "kind": "context",
     "nodes": [{"id": "core", "label": "Payments", "type": "system", "drill": "containers"}],
     "edges": [{"from": "user", "to": "core", "label": "pays", "tech": "HTTPS", "kind": "sync"}]},
    {"id": "containers", "name": "Containers", "kind": "container", "nodes": [], "edges": []}
  ],
  "decisions": [
    {
      "id": "ADR-001",                       // NNN suffix is used for file names on export
      "title": "Outbox + queue for events",
      "status": "accepted",                  // proposed|accepted|superseded|deprecated|rejected|hypothesis
      "source": "documented",                // documented|inferred|proposed
      "date": "2026-11-28",
      "context": "Why a decision was needed.",
      "options": [
        {"name": "Outbox + SQS", "pros": [""], "cons": [""], "chosen": true},
        {"name": "Call provider inline", "pros": [""], "cons": [""]}
      ],
      "decision": "One sentence: what was decided.",   // required
      "rationale": "Why this option won.",              // omit for hypotheses
      "consequences": {"positive": [""], "negative": [""]},
      "quality": {"latency": "+", "cost": "-"},          // ++ + 0 - --  (ids from quality[])
      "review_trigger": "Revisit if …",
      "supersedes": "ADR-000", "superseded_by": null,
      "evidence": ["src/events/outbox.ts:10-48"],
      "references": ["RFC-12", "link text"]
    }
  ],
  "risks": [
    {"risk": "", "probability": "low|medium|high", "impact": "low|medium|high", "mitigation": "", "decisions": ["ADR-001"]}
  ]
}
```

## Node types

| type | Use for |
| --- | --- |
| `person` | user, role, operator |
| `system` | the system being described (context level) |
| `external` | third-party system, SaaS, legacy you don't own |
| `container` / `service` | API, backend app, worker (deployable unit) |
| `web` / `mobile` | front-end applications |
| `gateway` | API gateway, load balancer, BFF |
| `db` / `storage` / `cache` / `queue` | data stores, object storage, cache, queue/topic/bus |
| `function` | serverless function |
| `component` | module/class group inside a container (component level) |

## Edge kinds

`sync` (request/response, solid), `async` (events, messages, dashed), `data` (reads/writes to a store, dotted). Use `label` for the intent ("publishes order events") and `tech` for the protocol ("SQS", "gRPC").

## Status and source

| | documented | proposed | inferred |
| --- | --- | --- | --- |
| Meaning | a record exists (ADR, RFC, doc, PR, user said so) | you are proposing it now (design mode) | deduced from code, no record of why |
| Allowed status | any | proposed / accepted (if the user decides) | **hypothesis only** |

Supersede chains are two-way: the new decision has `supersedes`, the old one has `status: "superseded"` and `superseded_by`.
