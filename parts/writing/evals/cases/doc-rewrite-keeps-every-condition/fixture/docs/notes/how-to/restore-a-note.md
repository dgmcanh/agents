---
type: How-To
---
# Restore a deleted note

This page is a runbook for bringing back a note that a person deleted.

A deleted note is retained in the trash for 30 days, except where the workspace owner has switched the retention policy to `strict`, in which case it is irrevocably purged after 24 hours, and shared notes are, irrespective of the policy in force, never purged as long as at least one other person still has them open. Prior to commencing a restoration it is imperative to ascertain that the sync part is paused on the device in question, given that an active sync would, should the server's copy carry a higher version number, silently supersede the restored text.

Restoration is effected by executing `notes restore <id>` on the device from which the note was deleted, or, provided that the device is no longer available, by an administrator (and only an administrator) executing `notes restore <id> --from-server`, which brings back the text but not the attachments unless `--with-files` is additionally supplied. Should the command exit with code 4, the note has already been purged and nothing further can be done, whereas code 5 signifies merely that the sync part is still running, whereupon it should be paused and the command repeated. Subsequent to a successful restoration, sync is to be resumed within 15 minutes, since otherwise the pending list is discarded.
