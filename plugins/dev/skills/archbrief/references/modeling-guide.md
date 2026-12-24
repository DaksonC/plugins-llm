# Modeling guide

## 1. Start from the drivers

Before boxes, write down what forces the design:

- **Goals and non-goals** — what must be true, and what is explicitly out.
- **Constraints** — team size and skills, budget, deadlines, regulation (LGPD/GDPR, PCI), mandated tech.
- **Quality attributes (3–7)** — the "-ilities" that matter here, each with a measurable target when the user has one, and a priority. Typical: consistency, availability, latency, throughput, security/isolation, cost, time to market, operability, scalability, evolvability.

If the attributes are wrong, every trade-off after them is wrong. Ask about priorities when they are unclear and the choice would change the design.

## 2. Levels (C4)

| Level | Shows | Typical size |
| --- | --- | --- |
| Context | the system as one box, its users and external systems | 3–10 |
| Containers | deployable/runnable units and data stores inside the system | 5–15 |
| Components | the main parts inside the most important container | 5–15 |

- Add a component level only for containers where the internal structure carries important decisions.
- Link levels with `drill` on the node that the next level details.
- Connections stay within a level; an external system that appears in two levels is two nodes (one per level).

## 3. What deserves a decision record

Write an ADR when the choice is **significant and costly to reverse**:

- architectural style (monolith, modular monolith, microservices, serverless, event-driven)
- data store and data model; tenancy model; consistency approach
- integration patterns (sync vs async, outbox, saga, CQRS), protocols
- build vs buy, choice of critical vendor
- security boundaries (authN/Z, encryption, isolation)
- deployment topology, regions, scaling strategy

Don't write ADRs for routine choices (a library for dates, code style).

## 4. Writing a good decision

- **Context**: the situation and forces — not the solution.
- **Options**: real alternatives the team would plausibly consider, each with honest pros and cons.
- **Decision**: one sentence, specific ("unique index on (tenant, professional, start) inside a transaction"), not vague ("use the database for locking").
- **Rationale**: tie it to the quality attributes and constraints.
- **Consequences**: what gets better and **what gets worse** — every real decision has a cost.
- **Quality impact**: `++`, `+`, `0`, `-`, `--` per attribute the decision moves.
- **Review trigger**: a concrete condition to revisit ("if conflicts exceed 5% at peak"), not a date alone.

## 5. Reverse mode (existing systems)

1. Read what is documented first: `docs/adr`, `docs/`, `README`, RFCs, architecture notes, infra code (Terraform, Kubernetes, compose), CI config.
2. Map containers from deployable units (Dockerfiles, services in compose/k8s, serverless configs) and data stores from connection config — with `path:line` evidence.
3. Map components from module structure and the main call paths — with evidence.
4. For every important choice you can see but nobody wrote down: a decision with `source: "inferred"`, `status: "hypothesis"`, what you observed in `context`/`decision`, and evidence. No rationale — that is what someone must confirm.
5. Validate with `--repo-root` so every reference points to real lines.

## 6. Reading the Quality tab

- A column with a negative net on a high-priority attribute is a design smell: either the priority is wrong or a decision needs revisiting.
- "Trade-offs to explain" lists accepted decisions that hurt a high-priority attribute with no consequence recorded — fix the record, or the decision.
