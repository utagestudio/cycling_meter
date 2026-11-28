"""
Cycling meter state and calculation.

Threads:
- on_rotation() is called from the GPIO callback thread.
- request_reset() is called from the GPIO callback thread or the web thread.
  It only sets a flag; the reset itself is done in update().
- update() and save() are called only from the main thread.
- snapshot() can be called from any thread.

Time differences are measured with time.monotonic(), which is not affected
by clock adjustments (the Pi has no RTC and NTP corrects the clock after boot).
The elapsed time is the total time the program has been running in this
session, and it is saved with the rotation count to continue after restart.
"""
import json
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime

import config

logger = logging.getLogger(__name__)


class Meter:
    def __init__(self, data_file=config.DATA_FILE):
        self._data_file = data_file
        self._lock = threading.Lock()  # guards _count and _rotation_times
        self._reset_requested = threading.Event()

        self._count = 0
        self._rotation_times = deque()  # times of rotations in the cadence window
        self._last_signal = None    # time of the last signal (counted or not)
        self._last_rotation = None  # time of the last counted rotation
        self._saved_elapsed = 0  # elapsed seconds before this run
        self._run_start = time.monotonic()
        self._snapshot = {}

        self._load()
        self.update()

    # --- called from other threads ---

    def on_rotation(self):
        """ Called by the rotation sensor """
        now = time.monotonic()
        with self._lock:
            # Count only after a quiet time since the last signal, so a long
            # burst of chattering is still counted as one rotation
            quiet = None if self._last_signal is None else now - self._last_signal
            self._last_signal = now
            if quiet is not None and quiet < config.MIN_ROTATION_INTERVAL_SEC:
                logger.debug(f"Ignored chattering: {quiet:.3f}s after the last signal")
                return
            interval = None if self._last_rotation is None else now - self._last_rotation
            self._last_rotation = now
            self._count += 1
            self._rotation_times.append(now)
            count = self._count

        if interval is None:
            logger.debug(f"Rotation {count}")
        else:
            logger.debug(f"Rotation {count}: interval {interval:.3f}s")

    def request_reset(self):
        """ Ask the main loop to reset the session """
        self._reset_requested.set()

    def snapshot(self):
        """ Latest values calculated by update() """
        return self._snapshot

    # --- called from the main thread ---

    def update(self):
        """ Apply a reset request and recalculate the values """
        now = time.monotonic()

        with self._lock:
            if self._reset_requested.is_set():
                self._reset_requested.clear()
                self._count = 0
                self._rotation_times.clear()
                self._saved_elapsed = 0
                self._run_start = now
                logger.info("Session reset")

            while self._rotation_times and self._rotation_times[0] <= now - config.CADENCE_WINDOW_SEC:
                self._rotation_times.popleft()

            count = self._count
            recent = list(self._rotation_times)

        run_seconds = now - self._run_start
        # round(): updates come every ~1s, so int() could stay at the same
        # second when an interval is slightly shorter than 1s (e.g. 0.999s)
        elapsed_seconds = self._saved_elapsed + round(run_seconds)
        cadence = calc_cadence(recent, now)
        speed = cadence * config.WHEEL_CIRCUMFERENCE_M * 60 / 1000
        distance = count * config.WHEEL_CIRCUMFERENCE_M / 1000
        calories = count * config.CALORIES_PER_ROTATION

        # replace the whole dict so readers never see a half-updated one
        self._snapshot = {
            'speed': round(speed, 1),
            'distance': round(distance, 2),
            'elapsed_time': format_elapsed(elapsed_seconds),
            'elapsed_seconds': elapsed_seconds,
            'calories': round(calories, 1),
            'cadence': round(cadence, 1),
            'num': count,
            'last_update': datetime.now().isoformat(),
        }
        return self._snapshot

    def save(self):
        """ Save atomically: write a temp file, then replace the data file """
        tmp = self._data_file.with_name(self._data_file.name + '.tmp')
        try:
            with open(tmp, 'w') as f:
                json.dump(self._snapshot, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self._data_file)
        except OSError:
            logger.exception("Failed to save data")

    def _load(self):
        """ Restore the rotation count and the elapsed time saved before restart """
        try:
            with open(self._data_file) as f:
                data = json.load(f)
            self._count = int(data.get('num', 0))
            self._saved_elapsed = int(data.get('elapsed_seconds', 0))
            logger.info(f"Loaded saved data: num={self._count}, elapsed={self._saved_elapsed}s")
        except FileNotFoundError:
            logger.info("No saved data. Start a new session")
        except (OSError, ValueError) as e:
            logger.warning(f"Saved data is broken. Start a new session: {e}")


def calc_cadence(times, now):
    """ Rotations per minute from the rotation times in the cadence window.
    Uses the average interval, or the time since the last rotation if it is
    longer, so the cadence goes down smoothly when pedaling stops. """
    if len(times) < 2:
        return 0.0
    average = (times[-1] - times[0]) / (len(times) - 1)
    interval = max(average, now - times[-1])
    return 60 / interval


def format_elapsed(seconds):
    """ HH:MM:SS under 24 hours, otherwise only the number of days """
    if seconds >= 86400:
        days = seconds // 86400
        return f"{days} day" if days == 1 else f"{days} days"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"
