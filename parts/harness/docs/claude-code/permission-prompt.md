---
type: Reference
---
# The Bash permission prompt

This page is a reference on what a session and a mod can change in the Bash permission prompt of Claude Code: the title line, one notice line under the dialog, and whether the untrusted-directory warning shows.

| Part of the prompt | Who draws it | What changes it |
| --- | --- | --- |
| The dialog, the command, the options | the engine alone, per the mod API types of Claude Code build 2.1.316 | nothing: a mod cannot hide or redraw it, and the command always shows |
| The title line | the Bash call's `description` | the words of the `description`, such as `Open this PR? <repo>: <title>` |
| One line under the dialog | a mod | `$.ui.notice(tool_use_id, text)` |
| The untrusted-directory warning | the engine | dropping the leading `cd` of the command avoids it |

A request to make a prompt read better is met by rewording the Bash `description` and reshaping the command, never by a mod.
