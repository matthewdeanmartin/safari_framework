"""Drive an app without a window. Use it in tests, and to see what you drew."""

from __future__ import annotations

import time

from safari_ui.app import App
from safari_ui.keys import Key
from safari_ui.mouse import Mouse

__all__ = ["Robot"]


class Robot:
    """Presses keys and reads the screen."""

    def __init__(self, app: App) -> None:
        self.app = app

    def press(self, *names: str) -> Robot:
        """Press keys by name: ``press("down", "enter", "ctrl+s")``."""
        for name in names:
            if not self.app.running:
                raise RuntimeError(f"the app quit before {name!r} was pressed")
            self.app.press(Key.named(name))
            if self.app.running:
                self.app.render()  # parts learn their size by being drawn
        return self

    def wait(self, seconds: float = 10) -> Robot:
        """Wait until no screen is waiting for a background job."""
        end = time.monotonic() + seconds
        while True:
            self.app.collect()
            if not any(screen.busy for screen in self.app.front.screens):
                return self
            if time.monotonic() > end:
                raise TimeoutError("a background job did not finish")
            time.sleep(0.005)

    def play(self, seconds: float, *held: str) -> Robot:
        """Let a moving screen run for a while, with some keys held down."""
        front = self.app.front
        front.held.clear()
        front.held.update(held)
        frames = front.screen.frames
        for _ in range(round(seconds * frames)):
            if front.running and front.screen.frames:
                front.screen.tick(1 / frames)
        front.held.clear()
        return self

    def type(self, text: str) -> Robot:
        return self.press(*["enter" if char == "\n" else char for char in text])

    def mouse(self, *events: Mouse) -> Robot:
        """Send mouse events; x and y count characters from the top left."""
        for event in events:
            self.app.render()
            self.app.point(event)
        return self

    def click(self, text: str, clicks: int = 1) -> Robot:
        """Click on the first place where this text is shown."""
        for y, line in enumerate(self.lines):
            if (x := line.find(text)) >= 0:
                presses = [Mouse("press", x, y, clicks=n + 1) for n in range(clicks)]
                return self.mouse(*presses)
        raise AssertionError(f"{text!r} is not on the screen")

    @property
    def lines(self) -> list[str]:
        return [line.rstrip() for line in self.app.render().lines()]

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    @property
    def inverse(self) -> list[str]:
        """Every stretch of inverse text in the body, trimmed."""
        grid = self.app.render()
        return [run.strip() for y in range(1, 22) for run in grid.inverse_runs(y)]
