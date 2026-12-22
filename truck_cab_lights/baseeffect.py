"""Base interface for frame-based MicroPython LED effects."""


class BaseEffect:
    def __init__(self):
        self.finished = False

    def start(self, state):
        self.finished = False

    def update(self, state, dt_ms, zones):
        """Render one frame into zones. Never sleep or call zones.show()."""
        pass

    def stop(self):
        pass

