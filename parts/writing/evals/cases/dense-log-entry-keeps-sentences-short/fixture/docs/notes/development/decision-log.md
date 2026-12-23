---
type: Decision Log
---
# Decision log

This page is the log of the rulings on the notes app, newest last.

- **2026-11-03 — autosave writes to the device first**: every edit is stored on the device before anything is sent, with the pending list holding each note the server does not have yet, so an edit made offline survives a restart, and the editor itself never opens a connection to the server, which only the sync part does.
- **2026-11-10 — the server's copy wins a conflict**: when the device and the server both changed a note since the last sync, the server's copy replaces the one on the device, whatever the edit times say, and the device's text goes to the note's history for 30 days, from which the person can bring it back by hand, except on a shared note, where only its owner can.
- **2026-11-24 — sync pauses on a metered connection**: the sync part stops when the system reports a metered connection, unless the person switched "sync on mobile data" on, and the pending list keeps growing meanwhile, up to 500 notes, past which the oldest pending note is sent anyway, since a longer list makes the first sync after the pause time out.
