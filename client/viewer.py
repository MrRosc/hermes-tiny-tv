"""Display one current state at a time. No networking or browser required."""

from pathlib import Path
import time

from hermes_tiny_tv.wire import FINAL_SECONDS, STATES, read_frame

from .espd import open_display
from .themes import PULSE_COLORS, PULSE_STEP, Theme


DEMO = (
    "thinking", "searching", "checking", "reviewing", "coding", "working",
    "waiting", "asking", "drafting", "error", "done", "standby",
)
# Let the viewer show a steady nine before the overflow pulse and a final clear.
# Never inject sample counts in live mode.
DEMO_PENDING = dict(zip(DEMO, (0, 1, 1, 2, 2, 3, 8, 9, 10, 10, 10, 10), strict=True))
DEMO_STEP = 1.5


class Source:
    def __init__(self, path: Path | None, demo: bool, *, receive=None):
        if path is not None and receive is not None:
            raise ValueError("Select one status source")
        self.path = path
        self.receive = receive
        self.live = path is not None or receive is not None
        self.demo = demo
        self.started = None
        self.online = False
        self.pending = 0
        self.level = 0
        self._overflow_since = None

    def current(self, now: float) -> str | None:
        state = self._activity(now)
        if self.pending < 10:
            self._overflow_since = None
            self.level = 0
        else:
            if self._overflow_since is None:
                self._overflow_since = now
            # Skip missed steps on slow displays. Never queue obsolete frames.
            half = len(PULSE_COLORS) - 1
            step = int((now - self._overflow_since) / PULSE_STEP + 1e-8) % (2 * half)
            self.level = min(step, 2 * half - step)
        return state

    def _activity(self, now: float) -> str | None:
        if self.receive is not None:
            live = self.receive()
        else:
            live = read_frame(self.path) if self.path is not None else None
        self.online = live is not None
        state, self.pending = live or ("standby", 0)
        if state != "standby" or self.pending:
            self.demo = False
        if self.demo:
            if self.started is None:
                self.started = now
            elapsed = now - self.started
            index = int(elapsed / DEMO_STEP)
            if index < len(DEMO):
                if not self.live and elapsed < (len(DEMO) - 0.5) * DEMO_STEP:
                    self.pending = DEMO_PENDING[DEMO[index]]
                return DEMO[index]
            self.demo = False
        if self.live:
            return state
        return None


class USB:
    """Reconnect the same explicit port. Read the newest state after opening."""

    def __init__(self, port: str, theme: Theme, opener=open_display):
        self.port, self.theme, self.opener = port, theme, opener
        self.screen = None
        self.last = None
        self.last_pending = 0
        self.last_level = 0
        self.pulse_state = None
        self.pulse_frames = ()
        self.retry = self.refresh = self.ping = 0.0
        self.final_until = 0.0
        self.frames = {}

    def tick(self, source: Source) -> bool:
        now = time.monotonic()
        if now < self.retry:
            return True
        try:
            if self.screen is None:
                self.screen = self.opener(self.port)
                limit = self.screen.max_payload
                # Keep only the most recently used badge variant for each state.
                self.frames = {s: (0, self.theme.jpeg(s, limit)) for s in STATES}
            now = time.monotonic()
            state = source.current(now)
            if state is None:
                return False
            # A late final frame may expire on the next poll. Delay only a live
            # idle transition. The bell and any new activity still update now.
            if (state == "standby" and source.online and self.last in ("done", "error")
                    and now < self.final_until):
                state = self.last
            if (state != self.last or source.pending != self.last_pending
                    or source.level != self.last_level or now >= self.refresh):
                if source.pending >= 10:
                    if self.pulse_state != state:
                        self.pulse_frames = self.theme.pulse_jpegs(state, self.screen.max_payload)
                        self.pulse_state = state
                    jpeg = self.pulse_frames[source.level]
                else:
                    count, jpeg = self.frames[state]
                    if count != source.pending:
                        jpeg = self.theme.jpeg(state, self.screen.max_payload, source.pending)
                        self.frames[state] = source.pending, jpeg
                self.screen.show(jpeg)
                if state != self.last:
                    # Start after the first ACK. Badge redraws never restart this timer.
                    self.final_until = (time.monotonic() + FINAL_SECONDS
                                        if source.online and not source.demo and state in ("done", "error")
                                        else 0.0)
                self.last, self.last_pending = state, source.pending
                self.last_level = source.level
                self.refresh, self.ping = now + 30, now + 3
            elif now >= self.ping:
                self.screen.ping()
                self.ping = now + 3
            return True
        except OSError:
            self.close()
            self.retry = time.monotonic() + 1.5
            raise

    def close(self):
        if self.screen is not None:
            self.screen.close()
        self.screen = self.last = None
        self.final_until = 0.0
        self.last_pending = 0
        self.last_level = 0
        self.pulse_state = None
        self.pulse_frames = ()
        self.frames.clear()


def preview(theme: Theme, source: Source, grid: bool = False) -> None:
    from tkinter import Label, Tk
    from PIL import ImageTk

    window = Tk()
    window.title("Hermes Tiny TV")
    window.configure(background="#242a32")
    window.resizable(False, False)
    window.bind("<Escape>", lambda _: window.destroy())
    if grid:
        side = max(1, min(240, (window.winfo_screenheight() - 120) // 4,
                          (window.winfo_screenwidth() - 64) // 3))
        for i, state in enumerate(STATES):
            image = theme.render(state, DEMO_PENDING[state])
            image.thumbnail((side, side))
            tile = Label(window, bd=0)
            tile.image = ImageTk.PhotoImage(image, master=window)
            tile.configure(image=tile.image)
            tile.grid(row=i // 3, column=i % 3)
    else:
        panel = Label(window, bd=0, bg="black")
        panel.pack()
        last = None

        def update():
            nonlocal last
            state = source.current(time.monotonic())
            if state is None:
                window.destroy()
                return
            mode = "Demo" if source.demo else ("Live" if source.online else "Offline")
            key = state, source.pending, mode, source.level
            if last != key:
                if last is None or last[2] != mode:
                    window.title("Hermes Tiny TV / " + mode)
                frame = theme.render(state, source.pending, level=source.level)
                panel.image = ImageTk.PhotoImage(frame, master=window)
                panel.configure(image=panel.image)
                last = key
            window.after(80, update)

        window.after(0, update)
    window.mainloop()
