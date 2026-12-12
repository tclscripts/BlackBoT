"""
Runs the stats web server in a background thread and starts it again if it stops by itself.

A new server is started on every IRC connection, so stop() has to end the old one completely:
otherwise its threads stay behind and it keeps the port, pushing the next server to another one.
"""

import os
import sys
import threading
import time

from core.log import get_logger

logger = get_logger("stats_api_threaded")

MAX_FAILURES = 5        # quick failures in a row before giving up
HEALTHY_AFTER = 30      # seconds of running that reset the failure count
MAX_DELAY = 60


class StatsAPIServer:
    def __init__(self, sql_instance, bot_id: int, bot_instance=None, host: str = "0.0.0.0", port: int = 8000):
        self.sql = sql_instance
        self.bot_id = int(bot_id)
        self.bot = bot_instance
        self.host = host
        self.port = int(port)
        self._server = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="StatsAPIServer", daemon=True)

    def start(self):
        self._thread.start()

    def is_alive(self) -> bool:
        return self._thread.is_alive()

    def stop(self, timeout: float = 5.0):
        self._stop.set()
        if self._server:
            self._server.should_exit = True
        self._thread.join(timeout=timeout)
        if self._thread.is_alive():
            logger.warning("Stats API server is still closing its connections")

    def _run(self):
        failures = 0
        while not self._stop.is_set():
            started = time.monotonic()
            try:
                self._serve()
            except ImportError as e:
                logger.error(f"❌ Stats API needs a missing package: {e}")
                return
            except SystemExit:  # uvicorn's way of saying the port could not be opened
                logger.error(f"❌ Stats API could not listen on {self.host}:{self.port}")
            except Exception as e:
                logger.error(f"❌ Stats API crashed: {e}", exc_info=True)
            if self._stop.is_set():
                return

            failures = 1 if time.monotonic() - started > HEALTHY_AFTER else failures + 1
            if failures >= MAX_FAILURES:
                logger.error(f"❌ Stats API stopped {failures} times in a row; not starting it again")
                return
            delay = min(2 ** failures, MAX_DELAY)
            logger.warning(f"⚠️ Stats API stopped; starting it again in {delay}s")
            self._stop.wait(delay)

    def _serve(self):
        import uvicorn
        from modules.stats import stats_api

        stats_api.init_api(bot_id=self.bot_id, sql_instance=self.sql, bot_instance=self.bot)

        if sys.stdout is None:  # Windows without a console
            sys.stdout = open(os.devnull, "w")

        self._server = uvicorn.Server(uvicorn.Config(
            stats_api.app,
            host=self.host,
            port=self.port,
            log_level="error",
            access_log=False,
            use_colors=False,
            timeout_graceful_shutdown=2,
        ))
        if self._stop.is_set():  # stopped while starting
            return
        self._server.run()


def start_api_server_thread(sql_instance, bot_id: int, bot_instance=None, host: str = "0.0.0.0", port: int = 8000):
    server = StatsAPIServer(sql_instance, bot_id, bot_instance, host, port)
    server.start()
    return server
