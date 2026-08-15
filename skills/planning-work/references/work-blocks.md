# Work blocks from a feature checklist

A block is a queue one team can carry to the end without waiting on another block's source code.

1. Open the feature checklist and the technical specs it points at. List every line.
2. Group lines by the seam that isolates them. A block is independent only when everything it consumes is fixed somewhere other than another block's code: the infrastructure resources, a contract in the technical specs, or the platform as it runs today.
3. Write section 1 first — what makes a block independent in this topic — then one section per block, always in this shape:
   - **What it builds.** The checklist lines, named exactly as the checklist names them.
   - **What it assumes.** The resources and the contracts, and what keeps it free of each other block.
   - **How it is proved on its own.** A demonstration that never reads "it works once block N is done".
   - The block's real risk, the step with no precedent in the platform, and what lands late without stopping the block starting.
4. **A coupling you cannot remove is named, never hidden.** Where a block needs a synchronous call another block owns, it builds against a mock of the shape in the specs and swaps later. Say which two blocks and which call.
5. Close with three tables and one section: **coverage** — every checklist group, its lines, and the block that carries it, with shared lines listed as shared; **the seams** — each seam, the blocks either side, what crosses it, and how each side works without the other; and **what is not a block**, for work that looks like one and is spread across several.
6. One block holds all the infrastructure. Every coding block assumes it exists and is empty.
