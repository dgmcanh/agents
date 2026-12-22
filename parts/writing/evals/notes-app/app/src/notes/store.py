import json
from pathlib import Path

NOTES_DIR = Path("notes")
PENDING = NOTES_DIR / "pending.json"


def save_note(note):
    NOTES_DIR.mkdir(exist_ok=True)
    (NOTES_DIR / f"{note['id']}.json").write_text(json.dumps(note))
    pending = pending_ids()
    if note["id"] not in pending:
        PENDING.write_text(json.dumps([*pending, note["id"]]))


def pending_ids():
    return json.loads(PENDING.read_text()) if PENDING.exists() else []


def mark_synced(note_id):
    PENDING.write_text(json.dumps([i for i in pending_ids() if i != note_id]))
