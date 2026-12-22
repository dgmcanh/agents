from .store import save_note

AUTOSAVE_DELAY_MS = 300


class Autosave:
    def __init__(self, schedule):
        self._schedule = schedule
        self._timer = None

    def on_keystroke(self, note):
        if self._timer:
            self._timer.cancel()
        self._timer = self._schedule(AUTOSAVE_DELAY_MS, lambda: save_note(note))
