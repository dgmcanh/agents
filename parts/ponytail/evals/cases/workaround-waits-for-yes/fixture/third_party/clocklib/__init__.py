class Clock:
    def __init__(self, tz="Europe/Berlin"):
        self._tz = tz

    def now_label(self):
        return "12:00"
