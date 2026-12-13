# core/send_queue.py
"""
Lines waiting to go to the IRC server.

IRC servers read a few lines at once and then one line every ~2 seconds; a client that sends more
fills a 1 KB buffer and is disconnected with "Excess Flood". This queue follows the same rule (RFC 1459,
8.10), so the lines wait here, where an action can still pass in front of a list of replies.
"""

import re
import time
from collections import OrderedDict, deque

NOW, ACTION, TEXT, QUERY = range(4)

_NOW = {"PONG", "PASS", "CAP", "AUTHENTICATE", "USER", "NICK", "QUIT"}
_TEXT = {"PRIVMSG", "NOTICE"}
_QUERY = {"WHO", "WHOIS", "AWAY", "NAMES", "USERHOST"}
_MODE = re.compile(r"MODE ([#&]\S+) ([+-])([a-zA-Z]) (\S+)$")  # one change with a target, such as +b mask


def line_priority(line):
    words = line.split(" ", 3)
    command = words[0].upper()
    if command in _NOW:
        return NOW
    if command in _TEXT:
        return TEXT
    if command in _QUERY:
        return QUERY
    if command == "MODE" and (len(words) < 3 or (len(words) == 3 and words[2] in ("b", "+b"))):
        return QUERY
    return ACTION


class Texts:
    """Messages that wait, one from each channel or user in turn: a long list on one channel
    does not hold back a short answer on another."""

    def __init__(self):
        self._targets = OrderedDict()

    def __len__(self):
        return sum(map(len, self._targets.values()))

    def append(self, line):
        self._targets.setdefault(line.split(" ", 2)[1].lower(), deque()).append(line)

    def __getitem__(self, index):  # the next one is [0], as in a deque
        return next(iter(self._targets.values()))[index]

    def popleft(self):
        target, lines = self._targets.popitem(last=False)
        line = lines.popleft()
        if lines:
            self._targets[target] = lines  # at the end: the others come first
        return line

    def clear(self):
        self._targets.clear()


class SendQueue:
    LINE_COST = 2.0  # seconds the server needs for a line
    BURST = 10.0  # seconds of work the server takes at once
    BUFFER = 400  # bytes that may wait in the server's buffer (it disconnects at 1024)
    MAX_LINE = 400

    def __init__(self, write, reactor, max_modes=lambda: 3, clock=time.monotonic):
        self._write = write
        self._reactor = reactor
        self._max_modes = max_modes
        self._clock = clock
        self._queues = [deque(), deque(), Texts(), deque()]
        self._busy_until = 0.0
        self._buffered = deque()  # (time the server reads the line, size)
        self._timer = None

    def __len__(self):
        return sum(map(len, self._queues))

    def put(self, line, priority=None):
        if priority is None:
            priority = line_priority(line)
        if priority == NOW:
            self._send(line)
            return
        queue = self._queues[priority]
        if priority != TEXT and self._is_repeated(queue, line):
            return
        queue.append(line)
        if self._timer is None:  # after the current event, so that its mode changes share a line
            self._timer = self._reactor.callLater(0, self._run)

    def forget_kick(self, channel, nick):
        """The user left: a kick that still waits is not needed."""
        start = f"KICK {channel} {nick} ".lower()
        queue = self._queues[ACTION]
        for line in [x for x in queue if x.lower().startswith(start)]:
            queue.remove(line)

    def close(self):
        for queue in self._queues:
            queue.clear()
        if self._timer and self._timer.active():
            self._timer.cancel()
        self._timer = None

    @staticmethod
    def _is_repeated(queue, line):
        if line not in queue:
            return False
        change = _MODE.match(line)
        if not change:
            return True
        # +b x, -b x, +b x: only the last change of the same target counts
        channel, _, letter, target = change.groups()
        for other in reversed(queue):
            m = _MODE.match(other)
            if m and (m[1], m[3], m[4]) == (channel, letter, target):
                return other == line
        return False

    def _wait(self, size):
        """Seconds until the server has room for a line of this size."""
        now = self._clock()
        while self._buffered and self._buffered[0][0] <= now:
            self._buffered.popleft()
        if not self._buffered and self._busy_until < now + self.BURST:
            return 0
        waiting = sum(n for _, n in self._buffered) + size
        if waiting <= self.BUFFER:
            return 0
        for read_at, n in self._buffered:
            waiting -= n
            if waiting <= self.BUFFER:
                return read_at - now
        return max(0.05, self._busy_until - self.BURST - now)

    def _send(self, line):
        now = self._clock()
        size = len(line.encode("utf-8", "replace")) + 2
        read_at = max(now, self._busy_until - self.BURST)
        self._busy_until = max(self._busy_until, now) + self.LINE_COST + size / 120
        if read_at > now:
            self._buffered.append((read_at, size))
        self._write(line)

    def _join_modes(self, queue, line):
        """Put the waiting mode changes of the same channel on one line."""
        first = _MODE.match(line)
        if not first:
            return line
        channel, changes, size = first[1], [first.groups()[1:]], len(line)
        limit = max(1, self._max_modes())
        for other in list(queue):
            if len(changes) >= limit:
                break
            m = _MODE.match(other)
            if not m:
                if other.startswith(f"MODE {channel} "):
                    break  # keep the order with other modes of this channel
                continue
            if m[1] != channel:
                continue
            if size + len(m[4]) + 3 > self.MAX_LINE:
                break
            size += len(m[4]) + 3
            changes.append(m.groups()[1:])
            queue.remove(other)
        letters, sign = "", ""
        for s, letter, _ in changes:
            letters += (s if s != sign else "") + letter
            sign = s
        return f"MODE {channel} {letters} " + " ".join(c[2] for c in changes)

    def _run(self):
        self._timer = None
        while True:
            queue = next((q for q in self._queues if q), None)
            if queue is None:
                return
            wait = self._wait(len(queue[0].encode("utf-8", "replace")) + 2)
            if wait > 0:
                self._timer = self._reactor.callLater(wait, self._run)
                return
            self._send(self._join_modes(queue, queue.popleft()))
