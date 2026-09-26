# Work items from work blocks

An item is workable: clear input, clear work, clear output somebody else can test. An item is cut by topic, not by step.

**An item is one independent topic inside its block.** This is the rule the whole chain hangs on, and it is the only sizing rule you have — there are no points to cut against. One person owns the topic from start to finish and one review closes it, and that person does several days of work inside it. Cut by topic here; the delivery plan orders what this job hands it.

**Aim for five or six items per block.** A block that comes out with a dozen or more has been split by step, which is the failure this job exists to prevent. Group the steps of one subject into one item and let its `Done when` carry several checks.

**The failure looks like this.** A block that builds a storage layer, an intake path and a read surface is three items. Split by step it becomes: declare the schemas, build the writes, build the reads, build the entry point, build the parser, commit one command, refuse a command, publish after the commit, close one record, close the parent, serve the read calls, serve the write calls, publish the client. Every one of those is a real piece of work, and none of them is a topic. Nobody can take "build the writes" without also holding the schemas in their head, so the split bought a handover cost and no parallelism.

**Split by topic means split where the work stops depending on itself.** Two pieces belong in one item when finishing one leaves the other half-done, when they share the same data shape, or when the second is only provable by driving the first. They belong in two items when a different person could pick the second up a week later, having read only the specs and the first item's output.

- Everything carried on one subject is **one item**, not several: the same resource, the same repository, the same review. Five changes to one Lambda are one item. A spike that proves a thing and the work that builds it are one item. A layer and the calls that drive it are one item.
- A strict chain nothing outside it waits on is **one item**. Schemas, then writes, then reads: nobody can take the second without the first, so splitting buys nothing.
- Two pieces that do not wait on each other still go in **one item** when they are the last step on the same thing.
- Never cross the not-code line. Copy, and a written answer, are their own items whatever they sit beside.
- **The ceiling is the topic, not a number.** An item is too big when it spans two subjects that a reader of the specs would name separately, or when two people could carry it at the same time without tripping over each other. It is not too big because its `Done when` lists six checks or because it touches nine files.
- **The floor matters more.** An item is too small when its output is not demonstrable on its own, when its `Done when` can only be proved by also doing the next item, or when its title names a step — declare, wire, add, register, extend — rather than a thing that now works.

1. Split each block into items. Give each a stable id `<block>.<item>` in the heading. **The id never changes.** A later item is appended, never renumbered, even when it belongs in the middle.
2. Every item carries these fields, in this order. `Done when` carries one check per thing the item makes work, so a topic-sized item lists several:
   - **Input.** What already exists when the item starts, including the precedent in the codebase to copy and the spec section that fixes the shape.
   - **Work.** What gets built or changed, and in which repository, stack or package.
   - **Done when.** The concrete check that proves the output, driven through the block's seam. Something a reviewer can run.
   - **Runs after.** The items inside the same block that must land first, or `nothing`.
   - **Decided here.** Only when the item fixes a detail the specs leave to the build, and it states what the item fixes.
3. Open each block with one line naming its lanes — the chains that can run at the same time inside it — and which items start on day one.
4. **No item waits for a detail it does not need.** Where an attribute is loose, the item ships the narrower reading and a later item touches that attribute alone. Where the repository is not fixed, say which part is repository-independent so it starts now.
5. **The first item in a new home creates that home.** Where a block's items land in a folder, package or service that does not exist yet, one item creates it and every other item in the block runs after it: the folder, its manifest, its type-check and lint settings, its test runner with one check that passes, and the build entry point the pipeline calls. Same for the first item that needs a container, a database, a topic or a queue the local stack does not have today. An acceptance checklist never names this work, and no page upstream of you carries it.
6. A repeat across environments is one item per environment, not one item for all of them.
7. Restate the checklist coverage: every line of the acceptance checklist still lands in the block that owns it, and the items only divide that block's work.
