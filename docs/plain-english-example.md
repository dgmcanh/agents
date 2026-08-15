---
type: Agent Guide
---
# Plain English worked example

This page is a worked example of the Plain English rule in [doc-rules.md](doc-rules.md): one paragraph written twice, first the default way and then the plain way.

**Worked example — the same paragraph, twice.** Both describe what the Alteos system is for. The first is the default English an LLM writes; the second follows the Plain English rule.

Default English, do not write this way:

> Alteos is a digital insurance platform that provides an end-to-end capability set for embedded and partner-distributed insurance products. Leveraging a microservice architecture, it orchestrates the full policy lifecycle — from quotation and issuance through endorsements, billing, and claims handling — while a layered product-configuration mechanism enables partner-specific behaviour to be composed without bespoke code. Customer-, partner-, and operator-facing frontends sit atop the same service estate, thereby facilitating both self-service purchase journeys and internal operational workflows.

Plain English, write this way:

> Alteos is a digital insurance platform. Partners sell insurance products through it, and Alteos runs everything behind those products. Each part of the lifecycle is a separate microservice: quotation, policy issuance, endorsement, invoicing, payment and collection, claims. Product behaviour comes from a three-layer configuration merge (product, partner, system), so a new partner is set up by configuration, not by new code. Three frontends read the same services: a shop flow for customers who buy a policy, a partner portal, and an admin portal for operators.

What changed, and what did not:

- **Flavour words gone**: `leveraging`, `capability set`, `service estate`, `thereby facilitating`, `orchestrates`, `sit atop`, `bespoke`. None of them carries a fact.
- **Long sentences split**: the first version has one 40-word sentence; the second has one idea per sentence and an active subject in each (`partners sell`, `product behaviour comes from`, `three frontends read`).
- **Every technical term kept**: microservice, quotation, policy issuance, endorsement, invoicing, collection, claims, three-layer configuration merge. Plainness is the prose around them.
- **Facts gained, not lost**: the plain version names the three configuration layers and the three frontends. Vague nouns like `capability set` were hiding the absence of a fact, so removing them forces the real one in.
