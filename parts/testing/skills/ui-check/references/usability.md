# Usability: a person finishes their task on the screen

The look rules in `SKILL.md` prove that a screen is drawn right. The rules on this page prove that a person can use it. A screen can meet every spec line and every look check and still fail its users, because a spec that lists fields and controls gets exactly those fields and controls. `~/.handbook/parts/testing/docs/ui-check-reference.md`, section "Usability", holds the sources.

## The task table comes first

Build a screen from its task table, never from its data model. The table gives:

- who comes to the screen;
- the trigger, written as "when ___";
- the tasks, ranked by how often they happen, with every destructive and bulk action as a task of its own, since a walk covers only the paths its tasks take;
- the signal that tells the person each task worked;
- the states to design: first use, empty, loading, error, partial, no permission, and the screen after each action, ranked like the tasks by how often a person meets them.

The topic's `business-specs` holds the table (the `planning-work` skill). Where it has none, write the table in the design note, build from it without waiting for a ruling, and show it in the hand-back so the user can correct it.

**A spec line that works against a rule on this page**, such as a sort order or a result dialog the spec names, still holds: build it as the spec says, and the hand-back names the conflict, the rule and your recommendation for the user to rule on. Where that spec line can do harm without the person knowing, add the confirmation the "Actions" rules ask for, which keeps the spec and makes the harm visible. Where the spec is silent, the rules apply as written.

The table sets these rules:

- **What comes first on the screen answers the top task's question.** On a monitoring screen that question is "is there anything for me to do?", so it opens with that count, and the list is sorted by need, never by name or id.
- **Every control serves a task.** Cut a control that serves none. Do not show a field the person never decides on, such as an engine, a mode nobody switches, or an internal id.
- **Every container serves a task too.** Add no wrapper card, section, collapsible, switch per row or Open button unless a task in the table needs it: an item opens on a click on the item.
- **The words are the person's.** Never show an API field name, a code or an internal id as a label. A mark that carries meaning, such as a dot, a colour or an icon, gets a label or a legend the person can see without hovering.

## Defaults

- **A filter starts at every value and shows that it does.** An empty selection never means "nothing".
- **A section the top task needs starts open.**
- **A value most people pick the same way is offered as a preset.** Free entry is only for values that really vary.
- **The view lives in the URL**, so a link opens the same view.

## Feedback after an action

- **The result shows where the person acted.** The row or the item takes its new state at once, and goes back with an error if the request fails. A toast may add a summary. A second dialog that reports the result is never the feedback.
- **A toast says what changed and what happens next, in the person's words.** A count with no noun, or "Success", tells them nothing.
- **A pending or running state is visible and named** (retrying, queued), so the person can tell work in progress from work that is stuck.
- **A status never merges outcomes the person must tell apart.** Something the person threw away does not read as healthy or done.

## Actions

- **Confirm in proportion to the harm.** A low-impact action takes no dialog, and offers an undo where one is possible. A moderate one takes a dialog that says what will happen. A high-impact one takes the resource's name typed in.
- **A destructive or irreversible action says so in its dialog, and its button names the action and its object** ("Skip 3 messages", never "OK"). A choice that deletes data is never a bare checkbox.
- **A bulk action works on items the person can see and pick.** Rows carry a checkbox, and the bulk actions act on the picked rows. Before an action on a whole group is confirmed, show what is in the group: its count and why its items are there.
- **Row actions go in a "…" menu at the end of the row**, and the same menu opens on a right click. The most common actions may also sit on the row, as icon buttons shown while the row is hovered or focused, and always under `(hover: none)`, where no hover can show them; adding or removing a list item is such a button, never a switch.
- **One decision has one entry point.** Actions that are alternatives in one decision share a single button that opens the choice. They are not sibling buttons.

## Structure

- **One level of the task per page.** A list of groups leads to a child page for each group. Related tables show their link, through a count, a link or a breadcrumb.
- **Many items with shared attributes go in a table**, not in cards or a log.
- **Numbers shown beside a chart match the chart.**
- **Use the standard pattern for the job**: a dropdown menu for a list of actions, a button group for joined options, a toast for system news, a tab for a main view, a context menu on rows. Name the product people already use for the same job, and follow its pattern. Windows and panels follow the platform's convention: a panel the person resized keeps its size when the window resizes.

## No dead ends

- **Every state shows a way forward.** An empty state says why it is empty and what to do next. An error says what failed and what to do. A no-permission state names the permission and how to get it, and the navigation stays. A not-found page keeps the navigation and a way back.
- **What the person can create from the screen, they can also edit and remove from the screen.**
- **A task takes no more steps than its frequency deserves.** An assistant's or agent's path to a task is never longer than the manual path.

## The task walk

A **task walk** proves the rules above on the running screen. It runs before hand-back on every change that adds a screen or changes a task's steps.

1. **A fresh agent walks, never the builder**, since an agent grading its own work skews positive. It gets the task table, the state list and the running app. It never gets the code or the spec, since those tell it what the screen meant to do. The walker drives the app headless: a web page through `agent-browser`, a desktop app through a drive socket in a test build (the `manual-test` skill's `references/browser.md`, and the desktop app build skill's drive reference). An app with no drive yet needs one before the first walk, and that setup is often most of the walk's cost, so the design note plans it.
2. **For each task, at each step, it answers the cognitive-walkthrough questions**:
   - Would the person try to do the right thing here?
   - Would they notice that the right control is there?
   - Would they connect that control to their goal?
   - After acting, would they see that they made progress?

   It also counts the steps, screenshots each "no", and keeps the whole walk in mind, since a confusion on one screen carries over to the next.
3. **It opens every state on the list**, most frequent first, and asks whether the person can tell what happened and where to go next. A task or state it cannot reach, such as a native file picker, an outside service or a loading state too quick to catch, is listed as unwalked, never read as a pass.
4. **A finding names the task, the step it blocks or slows down, and what the person expected instead**, cut down to the fewest steps that still show it, so the fix starts from the fault and not from the walk. Looks and conventions are not findings by themselves: a model reviewer raises many of those, and most are not real problems.
5. **Each evidence shot shows the state its name claims.** `shasum <dir>/*.png | awk '{n[$1]++; f[$1]=f[$1]" "$2} END {for (h in n) if (n[h]>1) print f[h]}'` prints each set of shots that are the same picture. Each one is a capture that missed its state.

A model walker finishes tasks that people fail, and misses most of the places where people stumble. It also misses visual weight, such as which item looks loudest or what a toast covers, which stays with the pass's screenshot read. So the walk is a floor, not proof. The reply names what the walk could not show, and a screen people will use every day gets a person's look before it is done.
