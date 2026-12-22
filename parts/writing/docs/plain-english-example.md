---
type: Agent Guide
---
# Plain English worked example

This page is a worked example of the Plain English rule and of the Concise rule in [doc-rules.md](doc-rules.md): one paragraph written twice, first the default way and then the plain way; then one section written twice, long and concise.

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

## Concise worked example

**The same section, twice.** Each is a section of a lookup page for people who write an email configuration, and describes how an entry field is resolved; a spec would hold neither. The second follows the Concise rule.

Long, do not write this way:

> **Interpolation syntaxes.** `resolveVariables` in `@alteos-gmbh/templating` checks the value for `{{ ... }}` first: if it finds it, the whole value is rendered as a Nunjucks template with the context; otherwise it treats every `{some.path}` as a lodash `get` on the context. A path that does not resolve becomes an empty string, silently. In the simple syntax an ISO date string or a `Date` value is reformatted to `dd.MM.yyyy`, unless the caller turns the `formatDate` parameter off.

Concise, write this way:

> `resolveVariables` from `@alteos-gmbh/templating` reads every entry field.
>
> - **`{policy.customer.email}`** is the simple syntax: a lodash path on the context. A missing path becomes an empty string. A `Date`, or an ISO string such as `2026-08-18T06:19:15.402Z` or `2026-08-18`, is printed as `dd.MM.yyyy`, unless the caller turns the `formatDate` parameter off.
> - **`{{ policy.customer.email | upper }}`** is the Nunjucks syntax: the whole value is rendered as a template, with the filters and no date formatting.
> - **A value holding `{{ ... }}` takes the Nunjucks path for the whole value.**
> - **Fixed text and placeholders mix**: `"subject": "Versicherungsschein {policy_id}"`.

What changed, and what did not:

- **One bullet per syntax**, each led by an example value a reader can copy, instead of one paragraph that names both forms in one breath.
- **Every qualifier kept**: the empty string on a missing path, `dd.MM.yyyy`, the `formatDate` opt-out, the whole-value rule.
- **Examples from a real configuration**: the recipient placeholder and the subject line come from a product's `emails/configuration.json`, not from imagination.
- **The same facts in the same words**: `lodash path`, `empty string`, `Nunjucks`, every identifier unchanged.
