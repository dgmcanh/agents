# Work items from work blocks

An item is workable: clear input, clear work, clear output somebody else can test. An item is cut the size a person picks up.

**An item is one pick-up: one person, one sitting, one review.** This is the rule the whole chain hangs on. Cut it to that size here; the delivery plan schedules what this job hands it.

- Everything one person touches in one go is **one item**, not several: the same resource, the same repository, the same review. Five changes to one Lambda are one item. A spike that proves a thing and the work that builds it are one item.
- A strict chain nothing outside it waits on is **one item**. Schemas, then writes, then reads: nobody can take the second without the first, so splitting buys nothing.
- Two pieces that do not wait on each other still go in **one item** when they are the last step on the same thing.
- Never cross the not-code line. Copy, and a written answer, are their own items whatever they sit beside.
- Ceiling 13 points. Past that, split it.

1. Split each block into items. Give each a stable id `<block>.<item>` in the heading. **The id never changes.** A later item is appended, never renumbered, even when it belongs in the middle.
2. Every item carries these fields, in this order:
   - **Input.** What already exists when the item starts, including the precedent in the codebase to copy and the spec section that fixes the shape.
   - **Work.** What gets built or changed, and in which repository, stack or package.
   - **Done when.** The concrete check that proves the output, driven through the block's seam. Something a reviewer can run.
   - **Runs after.** The items inside the same block that must land first, or `nothing`.
   - **Decided here.** Only when the item fixes a detail the specs leave to the build, and it states what the item fixes.
3. Open each block with one line naming its lanes — the chains that can run at the same time inside it — and which items start on day one.
4. **No item waits for a detail it does not need.** Where an attribute is loose, the item ships the narrower reading and a later item touches that attribute alone. Where the repository is not fixed, say which part is repository-independent so it starts now.
5. **The first item in a new home creates that home.** Where a block's items land in a folder, package or service that does not exist yet, one item creates it and every other item in the block runs after it: the folder, its manifest, its type-check and lint settings, its test runner with one check that passes, and the build entry point the pipeline calls. Same for the first item that needs a container, a database, a topic or a queue the local stack does not have today. A feature checklist never names this work, and no page upstream of you carries it.
6. A repeat across environments is one item per environment, not one item for all of them.
7. Restate the checklist coverage: every line of the feature checklist still lands in the block that owns it, and the items only divide that block's work.
