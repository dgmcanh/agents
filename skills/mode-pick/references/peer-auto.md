# Peer auto — running peers with peerctl

This page is the how-to of the peer auto mode of the `mode-pick` skill: closing a peer and starting a fresh one, and renewing the leader. The rules of the mode are in `../SKILL.md`.

## Starting and driving a peer

The `peer-spawn` skill owns it: the brief, the tool list, `start`, `type`, `watch`, `screen`, `context`, `stop`, and the traps. This page holds only what a crew leader adds on top.

## Closing a peer and starting a fresh one

When a peer finishes its block, or its context passes 60% of its window:

1. The leader asks the peer for its handover: the `catches-<name>.md` file of the crew protocol, the traps, the doubtful results, what it built that nobody else has read, and what it would do first.
2. The leader reads the file, then runs `stop <name>`.
3. For remaining work, it starts a fresh peer under a new name, types "read <handover file>, then <next step>", and waits for its first message.

## Renewing the leader

When the leader's own context passes 60% of its window:

1. It reads its own context: `context <own name> <window>` for a peer leader, where `<window>` is its model's context window in tokens (`1000000` for a 1M model; the script's default of `200000` fits only a 200K model), or the last request's usage in its own transcript for one the person started.
2. It parks itself with the `park` skill: one prompt file holding the crew's state, each live peer's name and item, its own open items, and the line `renewals <n> of limit <limit>`.
3. At the limit it stops there and asks the person to start the successor. Below it, it starts its successor with the same tools, `peerctl` included: `start <name>-<n+1> --agent leader --model <model> --effort <effort> --add-dir <state folder> --tools '<tools>'`, then types "read <prompt file> and take over this crew".
4. It waits for the successor's first message, tells every live peer the new leader's name, and stops. A peer leader runs `stop <own name>` as its last action. A leader the person started tells the person to close it.

**This step needs a permission rule from the person.** Without it, the auto-mode classifier refuses to start a peer that may itself run `peerctl` ("Create Unsafe Agents"). The person adds an allow rule for `Bash(python3 <path>/peerctl.py:*)` to the workspace's `settings.local.json`, or starts the successor in a terminal of their own. The person sets the renewal limit.
