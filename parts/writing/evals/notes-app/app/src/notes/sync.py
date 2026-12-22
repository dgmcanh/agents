import json

from .store import NOTES_DIR, mark_synced, pending_ids, save_note

BATCH_SIZE = 20
REQUEST_TIMEOUT_S = 8


def resolve_conflict(local, remote):
    """Pick the copy that is kept when both sides changed the note."""
    return remote


def push_pending(api):
    for note_id in pending_ids()[:BATCH_SIZE]:
        local = json.loads((NOTES_DIR / f"{note_id}.json").read_text())
        remote = api.get(note_id, timeout=REQUEST_TIMEOUT_S)
        if remote and remote["version"] != local["version"]:
            local = resolve_conflict(local, remote)
            save_note(local)
        api.put(note_id, local, timeout=REQUEST_TIMEOUT_S)
        mark_synced(note_id)
