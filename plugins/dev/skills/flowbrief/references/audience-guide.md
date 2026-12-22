# Writing for each audience

The same model feeds every tab, but each field is read by a different person. Write each one for its reader.

## Business tab — PM, PD, CTO, directors

They have 60 seconds. They need: what is this, why now, what do you need from me.

- **summary**: 2–3 sentences. Lead with the outcome, then the decision needed and its deadline. No jargon (say "payment provider", not "PSP" — or explain it once).
  - Weak: "Implementation of Pix integration via PSP webhooks with idempotent txid handling."
  - Strong: "Add Pix to checkout to cut payment abandonment and card fees. We need the provider chosen by Jan 15 to start in February."
- **decisions**: only decisions someone must actually make, each with an owner and a date. This is the most useful section for leadership.
- **risks**: business-readable risks (delay, cost, fraud, customer impact), each with a mitigation and an owner. Use the scale honestly; a matrix full of "high/high" is noise.
- **metrics**: how you will know it worked. `current` only if the user gave it.
- **impact / costs / timeline**: only what the user stated or approved. Never invent numbers — leave the field out instead.
- **open_questions**: what is still undecided; it prevents false certainty.

## Flow tab — everyone

- The main path should read left-to-right (or top-down) like a sentence.
- Mark failures explicitly; designers and PMs often discover edge cases here.
- Sublabels explain *roles* ("creates the QR Code"), not implementation.

## QA tab — QA engineers and devs

Scenarios are generated from the graph, so the model's quality is the test plan's quality:

- Put the **condition** on decision exits and failures ("CPF invalid", "timeout 5 s") — they become scenario names and Gherkin steps.
- Add `qa.extra_scenarios` for what a graph cannot show: idempotency, concurrency, permissions, limits, data boundaries.
- `test_data`: sandbox accounts, boundary values. Never real customer data.
- `out_of_scope`: prevents testing what isn't being built.

## Technical tab — developers and architects

- `evidence` on every node/transition that came from code (`path:line`), validated with `--repo-root`.
- `detail`: the non-obvious (retries, timeouts, idempotency key, transaction boundary).
- `tech.nfr`: measurable targets (latency, availability, throughput).
- `tech.notes`: security and operational notes (signature validation, secrets handling, monitoring).

## Language

Write the model in the page's language (`meta.lang`). The interface strings (tabs, headers, Gherkin keywords) follow `pt-BR` or `en` automatically.
