---
type: Technical Spec
---
# The parts layout

This page is the layout of the parts in the `agents` source: what a part is cut by, where a piece goes, how a workspace's own parts are named, and which way a mention may point.

A part, a scope, a need, a mention and the groups of the harness are Handbook's terms. `handbook list` prints the parts, `handbook show <part>` a part's entries under their group, and `handbook graph` the needs between parts.

## The whole layout

Each line is one layer: the scope that turns its parts on, then the parts.

```
user scope        claude-code  contributing  ponytail  python-uv  vscode-integration
every workspace   core  board  done-gate  testing  writing  comments  peers  subagents
                  harness  housekeeping  repos-sync  react-tailwind
alteos, systems   jira  confluence  aws  kronos  secrets  remote-env  prok-integration  prod-config
                  local-stack  okf  ci-triage  firefighting  dave-ai  digests
alteos, its own   alteos-conventions  alteos-contributing  alteos-git  alteos-writing
self              self-conventions  self-contributing  self-git  cloudflare  rust  tauri
```

## What a part is cut by

- **A part is one job or one outside system**: the thing a person switches on or off as one.
- **Parts that every scope switches together and that name each other are one part.** `testing` holds test design, the manual test, the UI check, the polish session, the claim check and the bug hunt. `writing` holds the writing rules, the planning docs and the HTML pages for a reader.
- **An outside system has one part**: Jira, Confluence, AWS, Kronos, prok, the local stack, okf.
- **An MCP server or a plugin sits in the part of the job that uses it**, when one job uses it: the Datadog servers in `firefighting`, the TMetric server in `digests`, the Rust language server in `rust`, the Swift one in `tauri`.

## Where a piece goes

- **A part holds every piece about its topic, in every group**: Instructions, Knowledge, Tools, Delegation, Enforcement and State.
- **A piece sits in the part of the topic it is about, never in a part named for its surface.** An auto mode rule about Jira is in `jira`, an allow rule for `wrangler` in `cloudflare`, a skill override in the part that brings the skill.
- **`claude-code` holds the auto mode rules that have no topic**: the auto mode defaults and the rules on stopping processes.
- **A doc sits in the part whose job reads it.**

## A workspace's own parts

- **`<workspace>-conventions` holds what is the workspace's own and has no topic part**: its rules, its session settings, its allow rules, its auto mode environment, and its routers over shared skills.
- **`<workspace>-git` holds the workspace's git rules.**
- **`alteos-writing` stays its own part**, since it holds a gate hook.

## Mentions and needs

- **A mention points down the layers**, in the order of the diagram: a workspace's own part may name a system part or a shared part, and a system part a shared part. A shared part never names a system part or a workspace's own part.
- **Every part is a tool part or a workflow**, as `parts/tools.toml` lists them. A tool part names only the library tool parts it needs, those that bring nothing the model reads. A tool with nothing to teach and no code to share gets no part, and any part may name it. A workflow names only the workflows below it in the order `core`, `comments`, `writing`, `testing`, `done-gate`, `contributing`, `subagents`, `harness`, then `housekeeping` and `repos-sync`, then `self-git`, `self-conventions`, `self-contributing`, and calls a tool one workspace lacks by its role.
- **A role is a capability a workspace fills with a part of its own.** `[roles]` in `parts/tools.toml` lists each one with the words shared text calls it by, such as `ticket-tracker`, which Jira provides in Alteos and nothing provides in self. The part that fills it declares it in `provides`; a part of either kind that says the words needs it, as `"?ticket-tracker"` where the part works without one. The check refuses a role no list holds.
- **A part needs every part it names**, so a pointer never leads nowhere. `parts/harness/scripts/part-independence.py` lists each line that names a part outside the needs.
- **A line a shared part needs about one workspace sits in that workspace's own part.**

## What fixes a part's folder

- **A gate hook stays in the part that holds it.** Removing a gate hook from a scope waits for the person, and a gate whose script is gone refuses every call of its matcher until then.
- **A part keeps its folder name once a permission, an auto mode rule or a settings value names its path**: `peers`, `kronos`, `secrets` and `claude-code`.
