# Changelog

## 1.0.0 — 2026-12-24
- First release: architecture model with C4 levels (context, containers, components) and drill-down.
- Decisions as first-class records (options, trade-offs, consequences, quality impact, review trigger, supersede chain) linked to components and connections.
- Honesty rule enforced by the validator: decisions inferred from code must be hypotheses (AB008).
- Offline page with Overview, Map, Decisions and Quality tabs; quality-attribute matrix with net balance and trade-offs to explain.
- Validation with structured diagnostics (AB001–AB021), evidence checked against the repository with `--repo-root`.
- ADR export to markdown with index, never overwriting files the tool did not create (unless `--force`).
