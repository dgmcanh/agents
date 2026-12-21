# How the ponytail plugin shares the reply with the workspace rules

- Ponytail owns code: scope, what to build or skip, change size, `shortcut:` comments, and tests only where the `agents` parts' rule files do not load. A comment never opens with `ponytail:`, the older prefix: a tool name as a prefix is banned.
- Where the `agents` parts' rule files load, they own the reply: its order, its voice, the numbered asks. No output style is set.
- Keep ponytail's closing skipped/risk line as one labelled line above the asks.
