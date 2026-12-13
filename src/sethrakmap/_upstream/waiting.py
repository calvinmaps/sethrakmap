"""Shim for aider.waiting.Spinner. Not upstream code.

Aider shows an animated spinner while the map builds. A CLI that writes the map
to stdout or a file shouldn't, so this one is silent.
"""


class Spinner:
    def __init__(self, text: str = ""):
        self.text = text

    def step(self, text: str | None = None) -> None:
        pass

    def end(self) -> None:
        pass
