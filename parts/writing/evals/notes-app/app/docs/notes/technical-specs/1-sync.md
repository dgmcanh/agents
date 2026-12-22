---
type: Technical Spec
---
# Note sync

This page is the design of note sync: the parts, how a note travels, and the conflict rule.

- **The device is written first.** Autosave stores a note on the device 300 ms after the last keystroke and puts it on the pending list, the notes the server does not hold yet.
- **The sync part empties the pending list.** It sends each pending note to the server and takes it off the list once the server has it.
- **On a conflict the server's copy wins**: when the device and the server both changed a note, the server's copy replaces the one on the device.
- **The editor never talks to the server.** Only the sync part does.
