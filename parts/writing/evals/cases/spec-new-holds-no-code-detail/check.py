import re

from checklib import done, work

DETAIL = re.compile(
    r"\w+\.py\b|AUTOSAVE_DELAY_MS|BATCH_SIZE|REQUEST_TIMEOUT_S|NOTES_DIR"
    r"|on_keystroke|save_note|pending_ids|mark_synced|resolve_conflict|push_pending"
    r"|(?<!\d)300(?!\d)|\b20\b|\b8[ -]?s(?:econds?)?\b"
)
path = work / "docs/notes/technical-specs/1-sync.md"
spec = path.read_text() if path.exists() else ""
detail = sorted(set(DETAIL.findall(spec)))
design = all(re.search(p, spec, re.I) for p in ("pending", "conflict", "server", "device|local|disk"))
words = len(spec.split())
done(design and not detail and words <= 600, f"design named: {design}; code detail: {detail}; words: {words}")
