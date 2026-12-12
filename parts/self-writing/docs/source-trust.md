---
type: Agent Rulebook
---
# Source trust order

This page is the order an agent trusts sources in when they disagree: the order for what a rule or a domain fact is, the order for what the system does, and the tie-breaks. [confidence.md](../../done-gate/docs/confidence.md) takes the owning source of a claim from this order.

## What a rule is

Most trusted first.

1. **Law, standards and datasheets** — an RFC, NIST, OWASP, a W3C or WHATWG spec, a tax or finance regulation, a hardware datasheet.
2. **The project's own specs** — its `business-specs` and `technical-specs`, in the project's `docs/` or under `docs/<project>/` here. The user owns the product, so a spec is the product's rule; one that breaks a law or a standard above it is a defect.
3. **The vendor's own docs** — the reference, the changelog and the issue tracker of the library, platform or device, at the version the project uses.
4. **Papers and measured studies.**
5. **Other web pages** — blogs, forums, Stack Overflow, an answer from another AI. A lead to one of the sources above, never the source.
6. **Memory and model knowledge.**

## What the system does

Most trusted first.

1. **Running it** — the app, the endpoint, the database, the flashed board.
2. **The code at the commit under question.**
3. **Its tests.** A test can be skipped or stale.
4. **`docs/` findings** — dated; read the status line first.
5. **Memory and model knowledge.**

## Tie-breaks

- **A newer version of the same standard or vendor doc beats the older one.** Match the vendor doc to the version in the project's lockfile.
- **Otherwise the higher source wins**, and the disagreement goes in the topic's `sync-log.md`.
- **When the rule and the behaviour disagree, pick neither.** It is a bug or a stale rule: record it and ask the user.
