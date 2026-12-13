"""
Writes in the log when an answer could not come in time, and why: the bot itself was blocked,
or the connection to the IRC server was slow.
"""
import sys
import threading
import time
import traceback

from core.log import get_logger

logger = get_logger("lag")

BLOCKED = 3  # seconds without any work of the main thread
SLOW_SERVER = 5  # seconds until the server answers a PING


class Watch:
    def __init__(self, reactor, clock=time.monotonic):
        self._reactor = reactor
        self._clock = clock
        self._alive = clock()
        self._ping_sent = None
        self._stop = threading.Event()
        self._main = threading.get_ident()
        self._beat()
        threading.Thread(target=self._look, name="lag_watch", daemon=True).start()

    def _beat(self):
        self._alive = self._clock()
        if not self._stop.is_set():
            self._timer = self._reactor.callLater(1, self._beat)

    def _look(self):
        """Runs in its own thread, so that it can see what the main thread is busy with."""
        where, since = None, None
        while not self._stop.wait(1):
            alive = self._alive
            if where and alive != since:
                logger.warning(f"The bot was blocked for about {alive - since:.0f} seconds, in:\n{where}")
                where = None
            elif not where and self._clock() - alive > BLOCKED:
                frame = sys._current_frames().get(self._main)
                where, since = "".join(traceback.format_stack(frame)[-8:]) if frame else "?", alive

    def ping(self):
        self._ping_sent = self._ping_sent or self._clock()

    def pong(self):
        if self._ping_sent is None:
            return
        took, self._ping_sent = self._clock() - self._ping_sent, None
        if took > SLOW_SERVER:
            logger.warning(f"The IRC server answered a PING after {took:.0f} seconds")

    def close(self):
        self._stop.set()
        if self._timer.active():
            self._timer.cancel()
